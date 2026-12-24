"""Use Case 1 - Step 7: compare supplier quotations (Python + CrewAI agents)."""
import json
import logging
import os
import re
import time
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv
from openpyxl import load_workbook

from shared.odoo_client import ROOT, OdooClient

load_dotenv(ROOT / ".env")
os.environ.setdefault("CREWAI_TELEMETRY_OPT_OUT", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
_region = os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION")
os.environ.setdefault("AWS_REGION_NAME", _region or "")
os.environ.setdefault("AWS_DEFAULT_REGION", _region or "")

ai_log = logging.getLogger("ai_usage_compare")
if not ai_log.handlers:
    h = logging.FileHandler(ROOT / "logs" / "ai_usage.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    ai_log.addHandler(h)
    ai_log.setLevel(logging.INFO)

_odoo = None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


def _required_by(requests_xlsx):
    """Product code -> earliest Required By date from the purchase request Excel."""
    ws = load_workbook(requests_xlsx, data_only=True).active
    headers = [c.value for c in ws[1]]
    dates = {}
    for values in ws.iter_rows(min_row=2, values_only=True):
        row = dict(zip(headers, values))
        code, req = row.get("Product Code"), row.get("Required By")
        if not code or not req or not row.get("Quantity"):
            continue
        d = req.date() if hasattr(req, "date") else date.fromisoformat(str(req))
        dates[code] = min(d, dates.get(code, d))
    return dates

def _json_block(text):
    """Pull the first JSON object out of an AI answer (handles ```json fences and extra text)."""
    text = str(text or "").strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("AI answer contained no JSON")
    return json.loads(text[start:end + 1])


# ---------------------------------------------------------------- fact checking
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _norm(token):
    try:
        return f"{float(str(token).replace(',', '')):.2f}"
    except ValueError:
        return None


def _allowed_numbers(comparison):
    """Every number the AI is allowed to mention: figures from the quotations, their differences, small counts."""
    ok = {f"{i:.2f}" for i in range(0, 11)}

    def add(v):
        if v is None:
            return
        if isinstance(v, (int, float)):
            for x in (v, round(v, 2), round(v, 1), round(v)):
                ok.add(f"{float(x):.2f}")
        else:
            for t in NUM_RE.findall(str(v)):
                n = _norm(t)
                if n:
                    ok.add(n)

    for p in comparison:
        for v in (p["product"], p["product_code"], p["qty"], p.get("required_by"), p.get("last_price")):
            add(v)
        quotes = p["quotes"]
        add(len(quotes))
        for q in quotes:
            for k in ("rfq", "unit_price", "subtotal", "total_incl_gst", "delivery_days", "expected_date", "vs_last_price_pct"):
                add(q.get(k))
        for a in quotes:
            for b in quotes:
                for k in ("unit_price", "subtotal", "total_incl_gst"):
                    diff = a[k] - b[k]
                    if diff > 0:
                        add(diff)
                        if b[k]:
                            add(diff / b[k] * 100)
    return ok


def _text_ok(text, allowed):
    """True when every number in the text really appears in (or follows from) the quotation data."""
    for t in NUM_RE.findall(text or ""):
        n = _norm(t)
        if n and n not in allowed:
            return False
    return True


def _rule_reason(p, q):
    """Plain factual reason, used when the AI's reason contains figures that are not in the quotations."""
    n = len(p["quotes"])
    if n == 1:
        return f"Only quotation received (total incl. GST Rs {q['total_incl_gst']:,.2f})."
    cheapest = min(p["quotes"], key=lambda x: x["total_incl_gst"])
    if cheapest["vendor"] == q["vendor"]:
        when = ", arrives by the required date" if q["meets_deadline"] else ""
        return f"Lowest total incl. GST (Rs {q['total_incl_gst']:,.2f}) of {n} quotations{when}."
    why = ("is out of stock" if not cheapest["available"] else
           "misses the required date" if not cheapest["meets_deadline"] else "was not selected")
    return (f"Total incl. GST Rs {q['total_incl_gst']:,.2f}; the cheaper quote from {cheapest['vendor']} "
            f"(Rs {cheapest['total_incl_gst']:,.2f}) {why}.")


def _d(iso):
    return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d-%m-%Y") if iso else "-"


# ---------------------------------------------------------------- comparison
def build_comparison(quotes_json, requests_xlsx, origin=None):
    """One entry per product: each vendor's LATEST real quote side by side + a rule-based best choice."""
    odoo = _client()
    quotes = json.loads(Path(quotes_json).read_text(encoding="utf-8"))
    extracted_lines = {l["line_id"]: l for q in quotes for l in q["lines"]}
    required = _required_by(requests_xlsx)

    # Newest RFQs first, so an older duplicate RFQ for the same vendor is skipped
    domain = [["origin", "=", origin]] if origin else [["origin", "=like", "UC1 %"]]
    rfqs = odoo.search_read("purchase.order", domain + [["state", "=", "sent"]],
                            ["id", "name", "partner_id"], order="id desc")
    products = {}
    for po in rfqs:
        vendor = po["partner_id"][1]
        lines = odoo.search_read("purchase.order.line", [["order_id", "=", po["id"]]],
                                 ["id", "product_id", "product_qty", "price_unit",
                                  "price_subtotal", "price_total", "date_planned"])
        for l in lines:
            name = l["product_id"][1]
            code = name.split("]")[0].strip("[")
            req = required.get(code)
            p = products.setdefault(code, {"product_code": code, "product": name,
                                           "product_id": l["product_id"][0], "qty": l["product_qty"],
                                           "required_by": req.isoformat() if req else None,
                                           "quotes": [], "no_reply": []})
            if any(q["vendor"] == vendor for q in p["quotes"]) or vendor in p["no_reply"]:
                continue  # older duplicate RFQ for the same vendor
            extracted = extracted_lines.get(l["id"])
            if not extracted:
                p["no_reply"].append(vendor)  # Odoo default price, not a real quotation
                continue
            expected = date.fromisoformat(l["date_planned"][:10])
            p["quotes"].append({
                "vendor": vendor, "rfq": po["name"], "line_id": l["id"],
                "unit_price": l["price_unit"], "subtotal": l["price_subtotal"],
                "total_incl_gst": l["price_total"],
                "delivery_days": extracted.get("delivery_days"),
                "expected_date": expected.isoformat(),
                "available": extracted.get("available", True),
                "meets_deadline": (expected <= req) if req else True,
            })

    result = []
    for code in sorted(products):
        p = products[code]
        if not p["quotes"]:
            continue
        last = odoo.search_read("purchase.order.line",
                                [["product_id", "=", p["product_id"]], ["order_id.state", "in", ["purchase", "done"]]],
                                ["price_unit", "partner_id"], limit=1, order="id desc")
        p["last_price"] = last[0]["price_unit"] if last else None
        p["last_vendor"] = last[0]["partner_id"][1] if last else None
        for q in p["quotes"]:
            q["vs_last_price_pct"] = (round((q["unit_price"] - p["last_price"]) / p["last_price"] * 100, 1)
                                      if p["last_price"] else None)
        ok = [q for q in p["quotes"] if q["available"] and q["meets_deadline"]]
        pool = ok or [q for q in p["quotes"] if q["available"]] or p["quotes"]
        best = min(pool, key=lambda q: (q["total_incl_gst"], q["delivery_days"] or 999))
        p["rule_based_choice"] = best["vendor"]
        result.append(p)
    return result


# ---------------------------------------------------------------- CrewAI
def run_supplier_comparison_crew(comparison):
    """Analyst agent chooses a supplier per product; writer agent writes the summary and risks (no figures)."""
    from crewai import LLM, Agent, Crew, Process, Task

    llm = LLM(model=f"bedrock/{os.environ['BEDROCK_MODEL_SMART']}", temperature=0)
    facts = [{"product_code": p["product_code"], "product": p["product"], "qty": p["qty"],
              "required_by": p["required_by"], "last_price_paid": p["last_price"],
              "no_quotation_from": p["no_reply"],
              "quotes": [{k: q[k] for k in ("vendor", "rfq", "unit_price", "subtotal", "total_incl_gst",
                                            "expected_date", "available", "meets_deadline", "vs_last_price_pct")}
                         for q in p["quotes"]]} for p in comparison]
    data = json.dumps(facts, indent=1)

    analyst = Agent(
        role="Procurement Analyst",
        goal="Choose the best supplier for each product for VAAHINI Pvt Ltd, Bengaluru.",
        backstory="You are an experienced buyer for an Indian manufacturer. You balance total cost including GST, "
                  "delivery against the required date, stock availability and price history. You are precise: "
                  "you only ever quote figures exactly as they appear in the data you are given.",
        llm=llm, allow_delegation=False, verbose=False, use_stop_words=False)
    writer = Agent(
        role="Procurement Report Writer",
        goal="Explain the supplier selection to the Procurement Manager in plain words.",
        backstory="You write short, clear notes in Indian business English. The system adds every price, total "
                  "and date from the ERP, so you never write numbers yourself.",
        llm=llm, allow_delegation=False, verbose=False, use_stop_words=False)

    analyse = Task(
        description=(
            "Quotation data (JSON). unit_price is per unit; subtotal is excluding GST; total_incl_gst is the line "
            "total including GST:\n" + data + "\n\n"
            "For EACH product choose exactly one vendor from its quotes. Rules:\n"
            "1. Never choose a quote that is not available (out of stock) unless no other quote exists.\n"
            "2. Prefer quotes that meet the required_by date.\n"
            "3. Among those, prefer the lowest total_incl_gst; if the cheaper option is much slower, say so.\n"
            "4. Mention the change versus the last price paid when known.\n"
            "The reason must be 1-2 sentences. Copy any figure EXACTLY from the data - never calculate, round "
            "or invent prices, totals or dates.\n"
            'Return ONLY JSON: {"recommendations": [{"product_code": "...", "recommended_vendor": "...", '
            '"rfq": "...", "reason": "..."}]}'),
        expected_output="A JSON object with one recommendation per product.",
        agent=analyst)
    summarise = Task(
        description=(
            "Using the analyst's recommendations, write for the Procurement Manager:\n"
            "- summary: 2-3 sentences on the overall selection (which vendors, and why in words)\n"
            "- risks: up to 4 short points to watch (delivery, stock, single quotation, price rises, vendors who "
            "did not reply)\n"
            "Do NOT write any prices, amounts, quantities, percentages or dates - the system adds all figures "
            "from the ERP. Refer to vendors and products by name.\n"
            'Return ONLY JSON: {"summary": "...", "risks": ["...", "..."]}'),
        expected_output="A JSON object with summary and risks.",
        agent=writer, context=[analyse])

    start = time.time()
    crew = Crew(agents=[analyst, writer], tasks=[analyse, summarise], process=Process.sequential, verbose=False)
    result = crew.kickoff()
    usage = getattr(result, "token_usage", None)
    total_tokens = getattr(usage, "total_tokens", 0) if usage else 0
    ai_log.info("supplier_compare | crewai | %s | total=%s | %d ms",
                os.environ["BEDROCK_MODEL_SMART"], total_tokens, (time.time() - start) * 1000)

    recs = _json_block(analyse.output.raw).get("recommendations", [])
    try:
        notes = _json_block(result.raw)
    except Exception:
        notes = {}
    allowed = _allowed_numbers(comparison)
    rejected = 0
    summary = str(notes.get("summary") or "").strip()
    if not _text_ok(summary, allowed):
        summary, rejected = "", rejected + 1
    risks = []
    for r in (notes.get("risks") or [])[:4]:
        if _text_ok(str(r), allowed):
            risks.append(str(r).strip())
        else:
            rejected += 1
    return {"recommendations": recs, "summary": summary, "risks": risks, "ai_text_rejected": rejected,
            "report_markdown": "", "tokens": total_tokens}


def check_recommendations(comparison, crew_result):
    """Every AI choice must be a real, valid quote, and every figure in its reason must be real."""
    allowed = _allowed_numbers(comparison)
    checked, warnings = [], []
    for p in comparison:
        code = p["product_code"]
        rec = next((r for r in crew_result["recommendations"] if r.get("product_code") == code), None)
        quote = rec and next((q for q in p["quotes"] if q["vendor"] == rec.get("recommended_vendor")), None)
        if not quote:
            warnings.append(f"{code}: AI gave no valid vendor - using rule-based choice")
            quote = next(q for q in p["quotes"] if q["vendor"] == p["rule_based_choice"])
            reason = _rule_reason(p, quote)
        else:
            reason = str(rec.get("reason", "")).strip()
            if not reason or not _text_ok(reason, allowed):
                warnings.append(f"{code}: AI reason contained figures not in the quotations - replaced with a factual reason")
                reason = _rule_reason(p, quote)
            if not quote["available"]:
                warnings.append(f"{code}: AI chose {quote['vendor']} which is OUT OF STOCK")
            if quote["vendor"] != p["rule_based_choice"]:
                warnings.append(f"{code}: AI chose {quote['vendor']}, rules suggest {p['rule_based_choice']}")
        if p["no_reply"]:
            warnings.append(f"{code}: no quotation from {', '.join(p['no_reply'])}")
        checked.append({"product_code": code, "product": p["product"], "qty": p["qty"],
                        "vendor": quote["vendor"], "rfq": quote["rfq"], "line_id": quote["line_id"],
                        "unit_price": quote["unit_price"], "total_incl_gst": quote["total_incl_gst"],
                        "expected_date": quote["expected_date"], "reason": reason})
    if crew_result.get("ai_text_rejected"):
        warnings.append(f"{crew_result['ai_text_rejected']} AI sentence(s) with invented figures were removed")
    return {"selection": checked, "warnings": warnings,
            "grand_total": round(sum(s["total_incl_gst"] for s in checked), 2)}


def _report_markdown(comparison, crew_result, checked):
    """The manager report - every figure comes from the ERP quotations, never from the AI."""
    chosen = {s["product_code"]: s for s in checked["selection"]}
    out = ["## Supplier Comparison Report", "",
           f"_Generated {datetime.now():%d-%m-%Y %H:%M} · all prices, totals and dates are taken from the ERP quotations._", "",
           "### Summary", "",
           crew_result.get("summary") or
           f"{len(comparison)} product(s) compared. The selection below gives the best value among quotations that are "
           "in stock and arrive by the required date.", "",
           "### Products", ""]
    for p in comparison:
        s = chosen[p["product_code"]]
        out.append(f"#### {p['product']} - qty {p['qty']:g}" + (f" · required by {_d(p['required_by'])}" if p["required_by"] else ""))
        out.append("")
        for q in sorted(p["quotes"], key=lambda x: x["total_incl_gst"]):
            bits = [f"Rs {q['unit_price']:,.2f} per unit", f"total incl. GST Rs {q['total_incl_gst']:,.2f}",
                    f"arrives {_d(q['expected_date'])}", "in stock" if q["available"] else "OUT OF STOCK",
                    "on time" if q["meets_deadline"] else "LATE vs required date"]
            if q["vs_last_price_pct"] is not None:
                bits.append(f"{q['vs_last_price_pct']:+.1f}% vs last price paid")
            mark = " ✅" if q["vendor"] == s["vendor"] else ""
            out.append(f"- **{q['vendor']}** ({q['rfq']}){mark}: " + " · ".join(bits))
        for v in p["no_reply"]:
            out.append(f"- **{v}**: no quotation received")
        totals = [q["total_incl_gst"] for q in p["quotes"]]
        saved = max(totals) - s["total_incl_gst"]
        out.append(f"- **Recommended: {s['vendor']} ({s['rfq']})** - {s['reason']}")
        if len(totals) > 1 and saved > 0:
            out.append(f"- Saving vs the highest quotation: **Rs {saved:,.2f}** incl. GST")
        out.append("")
    out += [f"### Total of recommended selection incl. GST: Rs {checked['grand_total']:,.2f}", ""]
    out += ["### Risks to watch", ""] + [f"- {r}" for r in (crew_result.get("risks") or ["No specific risks noted."])]
    if checked["warnings"]:
        out += ["", "## Automated checks", ""] + [f"- {w}" for w in checked["warnings"]]
    return "\n".join(out) + "\n"


def save_comparison(comparison, crew_result, checked, folder):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    md = _report_markdown(comparison, crew_result, checked)
    crew_result["report_markdown"] = md
    (out / "supplier_comparison.md").write_text(md, encoding="utf-8")
    (out / "supplier_comparison.json").write_text(json.dumps(
        {"comparison": comparison, "recommendations": crew_result["recommendations"],
         "summary": crew_result.get("summary"), "risks": crew_result.get("risks"),
         "selection": checked["selection"], "warnings": checked["warnings"],
         "grand_total": checked["grand_total"], "tokens": crew_result["tokens"]},
        indent=2), encoding="utf-8")
    return str(out / "supplier_comparison.md")
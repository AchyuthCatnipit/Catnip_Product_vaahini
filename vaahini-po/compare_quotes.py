"""Use Case 1 - Step 7: compare supplier quotations (Python + CrewAI agents)."""
import json
import logging
import os
import time
from datetime import date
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


# ---------------------------------------------------------------- comparison table
def build_comparison(quotes_json, requests_xlsx):
    """One entry per product: every vendor's quote side by side + a rule-based best choice."""
    odoo = _client()
    quotes = json.loads(Path(quotes_json).read_text(encoding="utf-8"))
    available = {l["line_id"]: l for q in quotes for l in q["lines"]}
    required = _required_by(requests_xlsx)

    rfqs = odoo.search_read("purchase.order", [["origin", "=like", "UC1 %"], ["state", "=", "sent"]],
                            ["id", "name", "partner_id"])
    products = {}
    for po in rfqs:
        lines = odoo.search_read("purchase.order.line", [["order_id", "=", po["id"]]],
                                 ["id", "product_id", "product_qty", "price_unit",
                                  "price_subtotal", "price_total", "date_planned"])
        for l in lines:
            name = l["product_id"][1]
            code = name.split("]")[0].strip("[")
            extracted = available.get(l["id"], {})
            expected = date.fromisoformat(l["date_planned"][:10])
            req = required.get(code)
            p = products.setdefault(code, {"product_code": code, "product": name,
                                           "product_id": l["product_id"][0],
                                           "qty": l["product_qty"],
                                           "required_by": req.isoformat() if req else None,
                                           "quotes": []})
            p["quotes"].append({
                "vendor": po["partner_id"][1], "rfq": po["name"], "line_id": l["id"],
                "unit_price": l["price_unit"], "subtotal": l["price_subtotal"],
                "total_incl_gst": l["price_total"],
                "delivery_days": extracted.get("delivery_days"),
                "expected_date": expected.isoformat(),
                "available": extracted.get("available", True),
                "meets_deadline": (expected <= req) if req else True,
            })

    for p in products.values():
        last = odoo.search_read("purchase.order.line",
                                [["product_id", "=", p["product_id"]],
                                 ["order_id.state", "in", ["purchase", "done"]]],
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
    return [products[k] for k in sorted(products)]


# ---------------------------------------------------------------- CrewAI agents
def _json_block(text):
    s, e = text.find("{"), text.rfind("}")
    return json.loads(text[s:e + 1])


def run_supplier_comparison_crew(comparison):
    """Analyst agent recommends a supplier per product; writer agent drafts the manager report."""
    from crewai import LLM, Agent, Crew, Process, Task

    llm = LLM(model=f"bedrock/{os.environ['BEDROCK_MODEL_SMART']}", temperature=0.2)
    data = json.dumps(comparison, indent=2)

    analyst = Agent(
        role="Procurement Analyst",
        goal="Choose the best supplier for each product for VAAHINI Pvt Ltd, Bengaluru.",
        backstory="You are an experienced buyer for an Indian manufacturer. You balance total cost "
                  "including GST, delivery against the required date, stock availability and "
                  "price history, and you explain every choice in one or two clear sentences.",
        llm=llm, allow_delegation=False, verbose=False, use_stop_words=False)
    writer = Agent(
        role="Procurement Report Writer",
        goal="Write a short, clear supplier comparison report for the Procurement Manager.",
        backstory="You write concise procurement reports in Indian business English. Amounts in Rs.",
            
        llm=llm, allow_delegation=False, verbose=False, use_stop_words=False)
    analyse = Task(
        description=(
            "Here is the quotation comparison data (JSON):\n" + data + "\n\n"
            "For EACH product choose exactly one vendor from its quotes. Rules:\n"
            "1. Never choose a quote that is not available (out of stock) unless no other quote exists.\n"
            "2. Prefer quotes that meet the required_by date.\n"
            "3. Among those, prefer the lowest total_incl_gst; if the cheaper option is much slower, "
            "say so in the reason.\n"
            "4. Mention the change versus the last price paid when known.\n"
            'Return ONLY JSON: {"recommendations": [{"product_code": "...", '
            '"recommended_vendor": "...", "rfq": "...", "reason": "..."}]}'),
        expected_output="A JSON object with one recommendation per product.",
        agent=analyst)
    report = Task(
        description=(
            "Using the analyst's recommendations and the same comparison data, write a Markdown "
            "report for the Procurement Manager with: (1) a one-paragraph summary, (2) for each "
            "product: the vendor options with unit price, total incl. GST, delivery date and stock "
            "status, then the recommendation and reason, (3) the total cost of the recommended "
            "selection incl. GST, (4) risks to watch. Keep it under 450 words. Use bullet lists, "
            "not tables."),
        expected_output="A Markdown report.",
        agent=writer, context=[analyse])

    start = time.time()
    crew = Crew(agents=[analyst, writer], tasks=[analyse, report],
                process=Process.sequential, verbose=False)
    result = crew.kickoff()
    usage = getattr(result, "token_usage", None)
    total_tokens = getattr(usage, "total_tokens", 0) if usage else 0
    ai_log.info("supplier_compare | crewai | %s | total=%s | %d ms",
                os.environ["BEDROCK_MODEL_SMART"], total_tokens, (time.time() - start) * 1000)

    recs = _json_block(analyse.output.raw)["recommendations"]
    return {"recommendations": recs, "report_markdown": result.raw, "tokens": total_tokens}


# ---------------------------------------------------------------- guard-rails + save
def check_recommendations(comparison, crew_result):
    """Make sure every AI choice is a real, valid quote. Flags differences from the rule-based choice."""
    by_code = {p["product_code"]: p for p in comparison}
    checked, warnings = [], []
    for code, p in by_code.items():
        rec = next((r for r in crew_result["recommendations"] if r.get("product_code") == code), None)
        quote = rec and next((q for q in p["quotes"] if q["vendor"] == rec.get("recommended_vendor")), None)
        if not quote:
            warnings.append(f"{code}: AI gave no valid vendor - using rule-based choice")
            quote = next(q for q in p["quotes"] if q["vendor"] == p["rule_based_choice"])
            reason = "Rule-based choice (AI recommendation invalid)."
        else:
            reason = rec.get("reason", "")
            if not quote["available"]:
                warnings.append(f"{code}: AI chose {quote['vendor']} which is OUT OF STOCK")
            if quote["vendor"] != p["rule_based_choice"]:
                warnings.append(f"{code}: AI chose {quote['vendor']}, rules suggest {p['rule_based_choice']}")
        checked.append({"product_code": code, "product": p["product"], "qty": p["qty"],
                        "vendor": quote["vendor"], "rfq": quote["rfq"], "line_id": quote["line_id"],
                        "unit_price": quote["unit_price"], "total_incl_gst": quote["total_incl_gst"],
                        "expected_date": quote["expected_date"], "reason": reason})
    return {"selection": checked, "warnings": warnings,
            "grand_total": round(sum(s["total_incl_gst"] for s in checked), 2)}


def save_comparison(comparison, crew_result, checked, folder):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    md = crew_result["report_markdown"]
    if checked["warnings"]:
        md += "\n\n## Automated checks\n" + "\n".join(f"- {w}" for w in checked["warnings"])
    (out / "supplier_comparison.md").write_text(md, encoding="utf-8")
    (out / "supplier_comparison.json").write_text(json.dumps(
        {"comparison": comparison, "recommendations": crew_result["recommendations"],
         "selection": checked["selection"], "warnings": checked["warnings"],
         "grand_total": checked["grand_total"], "tokens": crew_result["tokens"]},
        indent=2), encoding="utf-8")
    return str(out / "supplier_comparison.md")
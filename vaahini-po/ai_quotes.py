"""Use Case 1 - Step 6 (AI): extract supplier quotations with Bedrock (LangChain) and update Odoo."""
import json
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from langchain_aws import ChatBedrockConverse

from shared.odoo_client import ROOT, OdooClient

load_dotenv(ROOT / ".env")

ai_log = logging.getLogger("ai_usage")
if not ai_log.handlers:
    h = logging.FileHandler(ROOT / "logs" / "ai_usage.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    ai_log.addHandler(h)
    ai_log.setLevel(logging.INFO)

_odoo, _llm = None, None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


def _model():
    global _llm
    if _llm is None:
        _llm = ChatBedrockConverse(
            model=os.environ["BEDROCK_MODEL_ID"],
            region_name=os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION"),
            temperature=0,
            max_tokens=1500,
        )
    return _llm


PROMPT = """You extract supplier quotation data for a purchase team in India.

RFQ {rfq} asked the supplier to quote these lines:
{lines}

The supplier replied with this email:
---
{email}
---

Return ONLY a JSON object, with no other text, in exactly this shape:
{{"lines": [{{"line_id": <id from the list>, "unit_price": <rupees per unit, number or null>,
  "discount_percent": <number, 0 if none>, "delivery_days": <integer or null>,
  "available": <true or false>, "notes": "<short note>"}}],
 "gst_included": <true or false>, "validity_days": <integer or null>}}

Rules:
- Convert words to numbers ("thirty-one rupees" = 31). "@ 238/-" means 238 per unit.
- A discount on the whole order applies to every line.
- If an item is out of stock, set available to false, but still give its price and the later
  delivery time if mentioned (weeks x 7 = days).
- Include every line_id from the list exactly once. Use null when the email does not say.
"""


def _text(content):
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content


def _parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"AI did not return JSON: {text[:200]}")
    return json.loads(text[start:end + 1])

def quote_needs_extraction(quote_file):
    """'extract' if this reply should be read by the AI now, otherwise the reason to skip it.
    Skips RFQs that are no longer open and replies that were already read (saves AI tokens)."""
    rfq = Path(quote_file).stem
    odoo = _client()
    po = odoo.search_read("purchase.order", [["name", "=", rfq]], ["id", "state"], limit=1)
    if not po:
        return "skip - RFQ not found"
    if po[0]["state"] not in ("draft", "sent"):
        return f"skip - RFQ already {po[0]['state']}"
    done = odoo.search_read("mail.message",
                            [["model", "=", "purchase.order"], ["res_id", "=", po[0]["id"]],
                             "|", ["body", "ilike", "Quotation extracted by AI"],
                             ["body", "ilike", "AI could not read the quotation"]],
                            ["id"], limit=1)
    if done:
        return "skip - already read"
    return "extract"


def extract_quote(quote_file):
    """Read one saved reply (<RFQ>.txt), ask the AI for structured data, return the result."""
    path = Path(quote_file)
    rfq = path.stem
    odoo = _client()
    po = odoo.search_read("purchase.order", [["name", "=", rfq]], ["id", "partner_id"], limit=1)
    if not po:
        raise ValueError(f"RFQ {rfq} not found in Odoo")
    po = po[0]
    lines = odoo.search_read("purchase.order.line", [["order_id", "=", po["id"]]],
                             ["id", "product_id", "product_qty"])
    lines_txt = "\n".join(f"- line_id {l['id']}: {l['product_id'][1]}, qty {l['product_qty']:g}"
                          for l in lines)

    start = time.time()
    resp = _model().invoke(PROMPT.format(rfq=rfq, lines=lines_txt,
                                         email=path.read_text(encoding="utf-8")))
    usage = resp.usage_metadata or {}
    ai_log.info("quote_extract | %s | %s | in=%s out=%s total=%s | %d ms", rfq,
                os.environ["BEDROCK_MODEL_ID"], usage.get("input_tokens"),
                usage.get("output_tokens"), usage.get("total_tokens"),
                (time.time() - start) * 1000)
    data = _parse_json(_text(resp.content))

    by_id = {l["id"]: l for l in lines}
    out = []
    for item in data.get("lines", []):
        lid = int(item.get("line_id", 0))
        if lid not in by_id:
            continue
        price = item.get("unit_price")
        disc = float(item.get("discount_percent") or 0)
        out.append({
            "line_id": lid,
            "product": by_id[lid]["product_id"][1],
            "qty": by_id[lid]["product_qty"],
            "unit_price": price,
            "discount_percent": disc,
            # Python does the maths, not the AI
            "effective_unit_price": round(float(price) * (1 - disc / 100), 2) if price is not None else None,
            "delivery_days": item.get("delivery_days"),
            "available": bool(item.get("available", True)),
            "notes": item.get("notes", ""),
        })
    return {
        "rfq": rfq, "po_id": po["id"], "vendor": po["partner_id"][1], "lines": out,
        "missing_lines": [by_id[i]["product_id"][1] for i in by_id if i not in {l["line_id"] for l in out}],
        "gst_included": bool(data.get("gst_included", False)),
        "validity_days": data.get("validity_days"),
        "tokens": usage.get("total_tokens", 0),
    }


def update_rfq_from_quote(quote):
    """Write quoted prices and expected delivery dates to the RFQ lines; add a summary note.
    If the AI found no prices at all, nothing is changed and a 'please check' note is posted instead."""
    odoo = _client()
    priced = [l for l in quote["lines"] if l["effective_unit_price"] is not None]
    if not priced:
        body = ("<p><b>AI could not read the quotation</b></p>"
                "<p>No prices were found in the vendor's reply - please check the email and enter the prices "
                "manually, or ask the vendor to resend the quotation.</p>")
        odoo.call("purchase.order", "message_post", [quote["po_id"]],
                  body=body, message_type="comment", subtype_xmlid="mail.mt_note")
        return 0

    updated = 0
    rows = []
    for l in quote["lines"]:
        if l["effective_unit_price"] is not None:
            vals = {"price_unit": l["effective_unit_price"]}
            if l["delivery_days"]:
                when = date.today() + timedelta(days=int(l["delivery_days"]))
                vals["date_planned"] = f"{when.isoformat()} 10:00:00"
            odoo.write("purchase.order.line", [l["line_id"]], vals)
            updated += 1
        status = "in stock" if l["available"] else "OUT OF STOCK"
        days = f"{l['delivery_days']} days" if l["delivery_days"] else "delivery not stated"
        price = f"Rs {l['unit_price']} - {l['discount_percent']:g}% = Rs {l['effective_unit_price']}" \
            if l["effective_unit_price"] is not None else "price not found"
        rows.append(f"{l['product']}: {price} | {days} | {status}")
    if quote.get("missing_lines"):
        rows.append("Not quoted: " + ", ".join(quote["missing_lines"]))
    body = "<p><b>Quotation extracted by AI</b></p><p>" + "<br/>".join(rows) + "</p>"
    odoo.call("purchase.order", "message_post", [quote["po_id"]],
              body=body, message_type="comment", subtype_xmlid="mail.mt_note")
    return updated


def save_extracted_quotes(quotes, path):
    """Add this run's quotes to the file the comparison reads (keeps quotes read in earlier runs;
    a newer quote for the same RFQ replaces the older one)."""
    p = Path(path)
    try:
        existing = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        existing = []
    by_rfq = {q.get("rfq"): q for q in existing if isinstance(q, dict)}
    for q in quotes:
        by_rfq[q["rfq"]] = q
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(list(by_rfq.values()), indent=2), encoding="utf-8")
    return str(p)


def check_sample_answers(quotes):
    """Compare AI results with what the sample emails say (by vendor). Empty list = all correct."""
    expected = {("Mysore Packaging Co", "P002"): 29.5, ("Mysore Packaging Co", "P005"): 57,
                ("Karnataka Industrial Supplies", "P002"): 31, ("Karnataka Industrial Supplies", "P001"): 250,
                ("Sri Lakshmi Traders", "P001"): 238, ("Pune Electricals Pvt Ltd", "P008"): 2085.5,
                ("Chennai Steel & Fasteners", "P008"): 2120, ("Chennai Steel & Fasteners", "P005"): 54}
    problems = []
    for q in quotes:
        for l in q["lines"]:
            code = l["product"].split("]")[0].strip("[")
            want = expected.get((q["vendor"], code))
            if want is not None and l["effective_unit_price"] != want:
                problems.append(f"{q['rfq']} {q['vendor']} {code}: got {l['effective_unit_price']}, expected {want}")
            if (q["vendor"], code) == ("Chennai Steel & Fasteners", "P005") and l["available"]:
                problems.append(f"{q['rfq']} Chennai gloves should be OUT OF STOCK")
        if q["missing_lines"]:
            problems.append(f"{q['rfq']} missing lines: {q['missing_lines']}")
    return problems
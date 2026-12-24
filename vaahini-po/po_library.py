"""Use Case 1 keywords: read purchase requests and validate them against Odoo."""
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from shared.odoo_client import OdooClient

_odoo = None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


def _to_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        return date.fromisoformat(value.strip())
    return None


# ---------------------------------------------------------------- Step 1
def read_purchase_requests(path):
    """Read every non-empty row of the request Excel into a list of dicts."""
    ws = load_workbook(path, data_only=True).active
    headers = [c.value for c in ws[1]]
    rows = []
    for values in ws.iter_rows(min_row=2, values_only=True):
        if all(v in (None, "") for v in values):
            continue
        rows.append(dict(zip(headers, values)))
    return rows


# ---------------------------------------------------------------- Step 2
def validate_requests(requests):
    """Check each request against Odoo and return one result per request."""
    odoo = _client()
    today = date.today()
    seen = {}
    results = []

    for req in requests:
        issues, vendors, vendor_ids = [], [], set()
        product, supplier = None, None
        rid = str(req.get("Request ID") or "?")
        code = str(req.get("Product Code") or "").strip()
        pref = str(req.get("Preferred Supplier") or "").strip()
        dept = str(req.get("Department") or "").strip()

        # 1. Quantity
        try:
            qty = float(req.get("Quantity"))
        except (TypeError, ValueError):
            qty = None
        if qty is None or qty <= 0:
            issues.append("Quantity must be greater than 0")

        # 2. Product
        if not code:
            issues.append("Product code missing")
        else:
            found = odoo.search_read("product.product",
                                     [["default_code", "=", code], ["purchase_ok", "=", True]],
                                     ["id", "name", "product_tmpl_id"], limit=1)
            if not found:
                issues.append(f"Product {code} not found in Odoo")
            else:
                product = found[0]
                infos = odoo.search_read("product.supplierinfo",
                                         [["product_tmpl_id", "=", product["product_tmpl_id"][0]]],
                                         ["partner_id", "price", "delay"], order="price")
                vendor_ids = {i["partner_id"][0] for i in infos}
                vendors = [f"{i['partner_id'][1]} (Rs {i['price']:g}, {i['delay']} days)" for i in infos]
                if not infos:
                    issues.append(f"No vendor configured for {code}")

        # 3. Preferred supplier
        if pref:
            found = odoo.search_read("res.partner",
                                     [["name", "=", pref], ["supplier_rank", ">", 0]],
                                     ["id", "name"], limit=1)
            if not found:
                issues.append(f"Supplier '{pref}' not found in Odoo")
            else:
                supplier = found[0]
                if product and supplier["id"] not in vendor_ids:
                    issues.append(f"{pref} does not supply {code}")

        # 4. Required-by date
        try:
            required_by = _to_date(req.get("Required By"))
            if required_by and required_by < today:
                issues.append("Required By date is in the past")
        except ValueError:
            required_by = None
            issues.append("Required By date is not a valid date")

        # 5. Duplicate within the file
        if code:
            key = (code, qty, dept.lower(), pref.lower())
            if key in seen:
                issues.append(f"Duplicate of {seen[key]}")
            else:
                seen[key] = rid

        results.append({
            "request_id": rid,
            "department": dept,
            "product_code": code,
            "product_name": product["name"] if product else str(req.get("Product Name") or ""),
            "product_id": product["id"] if product else None,
            "quantity": qty,
            "preferred_supplier": pref,
            "supplier_id": supplier["id"] if supplier else None,
            "required_by": required_by.isoformat() if required_by else "",
            "status": "INVALID" if issues else "VALID",
            "issues": "; ".join(issues) if issues else "-",
            "available_vendors": ", ".join(vendors) if vendors else "-",
        })
    return results


def count_valid(results):
    return sum(1 for r in results if r["status"] == "VALID")


def write_validation_report(results, path):
    """Save the results as an Excel report (green = valid, red = invalid)."""
    cols = [("Request ID", "request_id", 11), ("Department", "department", 13),
            ("Product Code", "product_code", 13), ("Product", "product_name", 32),
            ("Quantity", "quantity", 10), ("Preferred Supplier", "preferred_supplier", 28),
            ("Required By", "required_by", 12), ("Status", "status", 10),
            ("Issues", "issues", 45), ("Available Vendors", "available_vendors", 60)]
    wb = Workbook()
    ws = wb.active
    ws.title = "Validation"
    ws.append([c[0] for c in cols])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    green, red = PatternFill("solid", fgColor="E2EFDA"), PatternFill("solid", fgColor="FCE4D6")
    for r in results:
        ws.append([r[c[1]] for c in cols])
        fill = green if r["status"] == "VALID" else red
        for cell in ws[ws.max_row]:
            cell.fill = fill
    for i, c in enumerate(cols):
        ws.column_dimensions[chr(65 + i)].width = c[2]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)


# ---------------------------------------------------------------- Step 3
def get_vendor_options(results):
    """For each VALID request: all vendors (price, lead time, email) + last purchase price."""
    odoo = _client()
    options = []
    for r in results:
        if r["status"] != "VALID":
            continue
        tmpl_id = odoo.read("product.product", [r["product_id"]],
                            ["product_tmpl_id"])[0]["product_tmpl_id"][0]
        infos = odoo.search_read("product.supplierinfo", [["product_tmpl_id", "=", tmpl_id]],
                                 ["partner_id", "price", "delay"], order="price")
        partner_ids = [i["partner_id"][0] for i in infos]
        emails = {p["id"]: p["email"] or "" for p in
                  odoo.read("res.partner", partner_ids, ["email"])} if partner_ids else {}
        last = odoo.search_read("purchase.order.line",
                                [["product_id", "=", r["product_id"]],
                                 ["order_id.state", "in", ["purchase", "done"]]],
                                ["price_unit", "partner_id", "order_id"],
                                limit=1, order="id desc")
        item = dict(r)
        item["vendors"] = [{
            "partner_id": i["partner_id"][0],
            "name": i["partner_id"][1],
            "email": emails.get(i["partner_id"][0], ""),
            "price": i["price"],
            "lead_days": i["delay"],
            "preferred": i["partner_id"][0] == r["supplier_id"],
        } for i in infos]
        item["last_price"] = last[0]["price_unit"] if last else "-"
        item["last_vendor"] = last[0]["partner_id"][1] if last else "-"
        item["last_po"] = last[0]["order_id"][1] if last else "-"
        options.append(item)
    return options


# ---------------------------------------------------------------- Step 4
def create_draft_rfqs(options):
    """Create one draft RFQ per vendor with all requested items that vendor supplies."""
    odoo = _client()
    by_vendor = {}
    for r in options:
        for v in r["vendors"]:
            by_vendor.setdefault(v["partner_id"], {"vendor": v, "lines": []})["lines"].append((r, v))

    rfqs = []
    for partner_id, data in by_vendor.items():
        req_ids = ", ".join(sorted({r["request_id"] for r, _ in data["lines"]}))
        origin = f"UC1 {req_ids}"
        existing = odoo.search_read("purchase.order",
                                    [["partner_id", "=", partner_id], ["origin", "=", origin],
                                     ["state", "=", "draft"]],
                                    ["id", "name", "amount_total"], limit=1)
        if existing:
            po, status = existing[0], "already exists"
        else:
            lines = []
            for r, v in data["lines"]:
                line = {"product_id": r["product_id"], "product_qty": r["quantity"],
                        "price_unit": v["price"]}
                if r["required_by"]:
                    line["date_planned"] = f"{r['required_by']} 10:00:00"
                lines.append((0, 0, line))
            po_id = odoo.create("purchase.order", {"partner_id": partner_id,
                                                   "company_id": odoo.company_id,
                                                   "origin": origin, "order_line": lines})
            po = odoo.read("purchase.order", [po_id], ["id", "name", "amount_total"])[0]
            status = "created"
        rfqs.append({"rfq": po["name"], "rfq_id": po["id"], "vendor": data["vendor"]["name"],
                     "email": data["vendor"]["email"], "requests": req_ids,
                     "lines": len(data["lines"]), "amount_total": po["amount_total"],
                     "status": status})
    return rfqs


def _sheet(ws, columns, rows):
    ws.append([c[0] for c in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    for row in rows:
        ws.append(row)
    for i, c in enumerate(columns):
        ws.column_dimensions[chr(65 + i)].width = c[1]


def write_rfq_report(options, rfqs, path):
    """Excel report: sheet 1 = vendor prices per request, sheet 2 = draft RFQs created."""
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Vendor Prices"
    rows = []
    for r in options:
        for v in r["vendors"]:
            rows.append([r["request_id"], r["product_code"], r["product_name"], r["quantity"],
                         v["name"], v["price"], v["lead_days"], "Yes" if v["preferred"] else "",
                         r["last_price"], r["last_vendor"], r["last_po"]])
    _sheet(ws1, [("Request", 10), ("Code", 8), ("Product", 32), ("Qty", 8),
                 ("Vendor", 30), ("Price (Rs)", 11), ("Lead days", 10), ("Preferred", 10),
                 ("Last price (Rs)", 15), ("Last vendor", 30), ("Last PO", 10)], rows)

    ws2 = wb.create_sheet("Draft RFQs")
    _sheet(ws2, [("RFQ", 10), ("Vendor", 30), ("Email", 28), ("Requests", 22),
                 ("Lines", 7), ("Total incl. GST (Rs)", 20), ("Status", 15)],
           [[q["rfq"], q["vendor"], q["email"], q["requests"], q["lines"],
             q["amount_total"], q["status"]] for q in rfqs])
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)



# ---------------------------------------------------------------- Step 5
import json
import urllib.request

MAILPIT_API = "http://localhost:8025/api/v1/messages?limit=100"


def send_rfqs(origin_prefix="UC1"):
    """Email every draft UC1 RFQ to its vendor (Odoo RFQ template + PDF) and mark it Sent."""
    odoo = _client()
    tmpl = odoo.search_read("mail.template",
                            [["model", "=", "purchase.order"],
                             ["name", "ilike", "Request for Quotation"]],
                            ["id", "name"], limit=1)
    if not tmpl:
        raise RuntimeError("Odoo RFQ email template not found")
    tmpl_id = tmpl[0]["id"]

    rfqs = odoo.search_read("purchase.order",
                            [["origin", "=like", f"{origin_prefix} %"],
                             ["state", "in", ["draft", "sent"]]],
                            ["id", "name", "partner_id", "state"], order="name")
    results = []
    for po in rfqs:
        vendor = po["partner_id"][1]
        email = odoo.read("res.partner", [po["partner_id"][0]], ["email"])[0]["email"]
        if po["state"] == "sent":
            results.append({"rfq": po["name"], "vendor": vendor, "email": email or "-",
                            "status": "ALREADY SENT"})
            continue
        odoo.call("mail.template", "send_mail", [tmpl_id], po["id"], force_send=True)
        odoo.write("purchase.order", [po["id"]], {"state": "sent"})
        odoo.call("purchase.order", "message_post", [po["id"]],
                  body=f"RFQ emailed to {email} by VAAHINI bot",
                  message_type="comment", subtype_xmlid="mail.mt_note")
        results.append({"rfq": po["name"], "vendor": vendor, "email": email, "status": "SENT"})
    return results


def check_rfq_email_received(rfq_name, email):
    """Look in Mailpit for the RFQ email to this vendor. Fails if missing or has no PDF."""
    with urllib.request.urlopen(MAILPIT_API, timeout=10) as resp:
        messages = json.load(resp).get("messages", [])
    for m in messages:
        to = [t.get("Address", "").lower() for t in m.get("To", [])]
        if rfq_name in m.get("Subject", "") and email.lower() in to:
            if m.get("Attachments", 0) < 1:
                raise AssertionError(f"Email for {rfq_name} has no PDF attached")
            return m["Subject"]
    raise AssertionError(f"No email found in Mailpit for {rfq_name} to {email}")



# Step 6 (read replies)
import html
import re

MAILPIT_BASE = "http://localhost:8025/api/v1"
REF_PATTERN = re.compile(r"\(Ref (P\d+)\)")


def _mailpit(path):
    with urllib.request.urlopen(MAILPIT_BASE + path, timeout=10) as resp:
        return json.load(resp)


def get_quotation_emails(bot_email="bot@vaahini.local"):
    """Collect supplier replies ('Re: ... (Ref Pxxxxx)') sent to the bot. Newest reply per RFQ."""
    replies = {}
    for m in _mailpit("/messages?limit=200").get("messages", []):  # newest first
        to = [t.get("Address", "").lower() for t in m.get("To", [])]
        subject = m.get("Subject", "")
        found = REF_PATTERN.search(subject)
        if bot_email not in to or not subject.lower().startswith("re:") or not found:
            continue
        rfq = found.group(1)
        if rfq in replies:
            continue
        full = _mailpit(f"/message/{m['ID']}")
        replies[rfq] = {
            "rfq": rfq,
            "from_email": m["From"]["Address"],
            "from_name": m["From"].get("Name", ""),
            "subject": subject,
            "received": m.get("Created", ""),
            "body": full.get("Text", "").strip(),
        }
    return [replies[k] for k in sorted(replies)]


def match_quotes_to_rfqs(quotes):
    """Link each reply to its RFQ and check it came from that RFQ's vendor."""
    odoo = _client()
    results = []
    for q in quotes:
        item = dict(q, po_id=None, vendor="-", status="")
        po = odoo.search_read("purchase.order", [["name", "=", q["rfq"]]],
                              ["id", "partner_id", "state"], limit=1)
        if not po:
            item["status"] = "UNKNOWN RFQ"
        else:
            po = po[0]
            item["po_id"], item["vendor"] = po["id"], po["partner_id"][1]
            vendor_email = odoo.read("res.partner", [po["partner_id"][0]], ["email"])[0]["email"] or ""
            if vendor_email.lower() != q["from_email"].lower():
                item["status"] = f"SENDER MISMATCH (expected {vendor_email})"
            elif po["state"] not in ("draft", "sent"):
                item["status"] = f"RFQ ALREADY {po['state'].upper()}"
            else:
                item["status"] = "MATCHED"
        results.append(item)
    return results


def save_quotes(matched, folder):
    """Save each MATCHED reply body as <RFQ>.txt for the AI step and for audit.
    Replies for RFQs that are already confirmed/cancelled or from the wrong sender are not saved."""
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for q in matched:
        if q.get("status") != "MATCHED":
            continue
        text = (f"From: {q['from_name']} <{q['from_email']}>\n"
                f"Subject: {q['subject']}\nReceived: {q['received']}\n\n{q['body']}\n")
        (out / f"{q['rfq']}.txt").write_text(text, encoding="utf-8")
    return str(out)


def log_quote_in_odoo(quote):
    """Post the supplier's reply in the RFQ's history (only once)."""
    odoo = _client()
    marker = "Quotation email received"
    already = odoo.search_read("mail.message",
                               [["model", "=", "purchase.order"], ["res_id", "=", quote["po_id"]],
                                ["body", "ilike", marker]], ["id"], limit=1)
    if already:
        return "already logged"
    body = (f"<p><b>{marker}</b> from {html.escape(quote['from_email'])}</p>"
            f"<p>{html.escape(quote['body']).replace(chr(10), '<br/>')}</p>")
    odoo.call("purchase.order", "message_post", [quote["po_id"]],
              body=body, message_type="comment", subtype_xmlid="mail.mt_note")
    return "logged"


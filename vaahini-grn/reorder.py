"""Use Case 2 - Steps 8 & 9: check stock vs minimum levels, create replenishment RFQs, notify Procurement."""
import math
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import grn_library as gl  # noqa: E402

STALE_DAYS = 7


# ---------------------------------------------------------------- Step 8
def _open_rfqs(odoo, product_id):
    """Open RFQ lines (draft/sent) for a product, split into recent (cover) and stale."""
    lines = odoo.search_read("purchase.order.line",
                             [["product_id", "=", product_id],
                              ["order_id.state", "in", ["draft", "sent"]]],
                             ["product_qty", "order_id"])
    recent, stale = [], []
    for l in lines:
        po = odoo.read("purchase.order", [l["order_id"][0]], ["name", "state", "create_date"])[0]
        age = (datetime.now() - datetime.strptime(po["create_date"], "%Y-%m-%d %H:%M:%S")).days
        item = {"rfq": po["name"], "qty": l["product_qty"], "state": po["state"], "age_days": age}
        (stale if po["state"] == "draft" and age > STALE_DAYS else recent).append(item)
    return recent, stale


def check_stock_levels():
    """Every reordering rule: on hand, incoming, open RFQs, forecast and the decision."""
    odoo = gl._client()
    rules = odoo.search_read("stock.warehouse.orderpoint", [],
                             ["product_id", "product_min_qty", "product_max_qty", "qty_on_hand"])
    results = []
    for r in rules:
        pid = r["product_id"][0]
        prod = odoo.read("product.product", [pid], ["default_code", "incoming_qty"])[0]
        recent, stale = _open_rfqs(odoo, pid)
        rfq_cover = sum(x["qty"] for x in recent)
        on_hand, incoming = r["qty_on_hand"], prod["incoming_qty"]
        forecast = on_hand + incoming + rfq_cover
        mn, mx = r["product_min_qty"], r["product_max_qty"]

        if on_hand + incoming >= mn:
            status, qty = "OK", 0
        elif forecast >= mn:
            status, qty = "COVERED", 0
        else:
            status, qty = "REORDER", math.ceil(mx - forecast)
        results.append({
            "product_id": pid, "code": prod["default_code"], "product": r["product_id"][1],
            "on_hand": on_hand, "incoming": incoming, "open_rfq_qty": rfq_cover,
            "forecast": forecast, "min": mn, "max": mx, "status": status, "order_qty": qty,
            "open_rfqs": [f"{x['rfq']} ({x['qty']:g}, {x['state']})" for x in recent],
            "stale_rfqs": [f"{x['rfq']} ({x['qty']:g}, draft, {x['age_days']} days old)" for x in stale],
        })
    return sorted(results, key=lambda x: x["code"] or "")


# ---------------------------------------------------------------- Step 9
def _cheapest_vendor(odoo, product_id):
    tmpl = odoo.read("product.product", [product_id], ["product_tmpl_id"])[0]["product_tmpl_id"][0]
    infos = odoo.search_read("product.supplierinfo", [["product_tmpl_id", "=", tmpl]],
                             ["partner_id", "price", "delay"])
    return min(infos, key=lambda i: (i["price"], i["delay"])) if infos else None


def create_replenishment_rfqs(levels):
    """One draft RFQ per cheapest vendor for every product with status REORDER."""
    odoo = gl._client()
    by_vendor = {}
    for p in levels:
        if p["status"] != "REORDER":
            continue
        v = _cheapest_vendor(odoo, p["product_id"])
        if not v:
            p["action"] = "NO VENDOR CONFIGURED"
            continue
        by_vendor.setdefault(v["partner_id"][0], {"vendor": v["partner_id"][1], "items": []})["items"].append((p, v))

    origin = f"UC2 REORDER {date.today().isoformat()}"
    rfqs = []
    for partner_id, data in by_vendor.items():
        lines = [(0, 0, {"product_id": p["product_id"], "product_qty": p["order_qty"],
                         "price_unit": v["price"],
                         "date_planned": f"{date.today() + timedelta(days=v['delay'] or 3)} 10:00:00"})
                 for p, v in data["items"]]
        po_id = odoo.create("purchase.order", {"partner_id": partner_id, "company_id": odoo.company_id,
                                               "origin": origin, "order_line": lines})
        po = odoo.read("purchase.order", [po_id], ["name", "amount_total"])[0]
        for p, v in data["items"]:
            p["action"] = f"RFQ {po['name']} to {data['vendor']} ({p['order_qty']:g} @ Rs {v['price']:g})"
        rfqs.append({"rfq": po["name"], "rfq_id": po_id, "vendor": data["vendor"],
                     "items": [f"{p['product']} x {p['order_qty']:g}" for p, _ in data["items"]],
                     "amount_total": po["amount_total"]})
    return rfqs


def notify_procurement(levels, rfqs):
    """Email the Procurement Manager (admin) a summary and add a To-Do on each new RFQ."""
    odoo = gl._client()
    admin = odoo.search_read("res.users", [["login", "=", "admin"]], ["id", "partner_id"], limit=1)
    if not admin or not rfqs:
        return "nothing to notify"
    admin_id, admin_partner = admin[0]["id"], admin[0]["partner_id"][0]

    low = "<br/>".join(f"{p['product']}: on hand {p['on_hand']:g}, incoming {p['incoming']:g}, "
                       f"min {p['min']:g} &rarr; order {p['order_qty']:g}"
                       for p in levels if p["status"] == "REORDER")
    stale = "<br/>".join(s for p in levels for s in p["stale_rfqs"]) or "None"
    for q in rfqs:
        body = (f"<p>Dear Procurement Team,</p><p>The following stock is below minimum level:</p>"
                f"<p>{low}</p><p>Replenishment RFQ <b>{q['rfq']}</b> has been prepared for "
                f"<b>{q['vendor']}</b>: {', '.join(q['items'])} (Rs {q['amount_total']:,.2f} incl. GST).</p>"
                f"<p>Stale draft RFQs (recommend cancel): {stale}</p>"
                f"<p>Please review and send the RFQ.<br/>VAAHINI bot</p>")
        odoo.call("purchase.order", "message_post", [q["rfq_id"]], body=body,
                  subject=f"Low stock - replenishment RFQ {q['rfq']} ready for review",
                  partner_ids=[admin_partner], message_type="comment", subtype_xmlid="mail.mt_comment")
        odoo.call("purchase.order", "activity_schedule", [q["rfq_id"]],
                  act_type_xmlid="mail.mail_activity_data_todo",
                  summary="Review replenishment RFQ (UC2)",
                  note="Stock below minimum - review quantities and send to vendor.",
                  user_id=admin_id)
    return f"notified for {len(rfqs)} RFQ(s)"


def write_reorder_report(levels, path):
    cols = [("Code", 7), ("Product", 34), ("On hand", 9), ("Incoming", 9), ("Open RFQ", 9),
            ("Forecast", 9), ("Min", 6), ("Max", 6), ("Status", 10), ("Order qty", 9),
            ("Action", 50), ("Stale RFQs", 40)]
    colours = {"OK": "E2EFDA", "COVERED": "FFF2CC", "REORDER": "FCE4D6"}
    wb = Workbook()
    ws = wb.active
    ws.title = "Stock Levels"
    ws.append([c[0] for c in cols])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    for p in levels:
        ws.append([p["code"], p["product"], p["on_hand"], p["incoming"], p["open_rfq_qty"],
                   p["forecast"], p["min"], p["max"], p["status"], p["order_qty"],
                   p.get("action", "-"), "; ".join(p["stale_rfqs"]) or "-"])
        for cell in ws[ws.max_row]:
            cell.fill = PatternFill("solid", fgColor=colours[p["status"]])
    for i, c in enumerate(cols):
        ws.column_dimensions[chr(65 + i)].width = c[1]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)
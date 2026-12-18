"""Read-only Odoo data for the portal (through the bot user)."""
import html
import re
import threading
from collections import defaultdict
from datetime import date, datetime, timedelta

from shared.odoo_client import OdooClient

_local = threading.local()
_tax_field = None

STATE_LABELS = {"draft": "RFQ", "sent": "RFQ Sent", "to approve": "To Approve",
                "purchase": "Purchase Order", "done": "Locked", "cancel": "Cancelled"}
PICK_LABELS = {"draft": "Draft", "waiting": "Waiting", "confirmed": "Waiting",
               "assigned": "Ready", "done": "Done", "cancel": "Cancelled"}
PO_FIELDS = ["name", "partner_id", "partner_ref", "date_order", "date_approve", "date_planned",
             "user_id", "origin", "state", "receipt_status", "invoice_status",
             "amount_untaxed", "amount_tax", "amount_total", "create_date"]


def odoo():
    """One Odoo connection per server thread (XML-RPC is not thread-safe)."""
    if not hasattr(_local, "client"):
        _local.client = OdooClient()
    return _local.client


def _count(model, domain):
    return odoo().call(model, "search_count", domain)


def _name(v):
    return v[1] if v else None


def strip_html(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def _tax_field_name():
    global _tax_field
    if _tax_field is None:
        f = odoo().call("purchase.order.line", "fields_get", attributes=["type"])
        _tax_field = "tax_ids" if "tax_ids" in f else "taxes_id"
    return _tax_field


# ---------------------------------------------------------------- purchase
def _po_row(p):
    return {"id": p["id"], "reference": p["name"], "vendor": _name(p["partner_id"]),
            "vendor_ref": p["partner_ref"] or None, "order_date": p["date_order"],
            "confirmed_on": p["date_approve"] or None, "expected_arrival": p["date_planned"] or None,
            "buyer": _name(p["user_id"]), "source": p["origin"] or None,
            "state": p["state"], "status": STATE_LABELS.get(p["state"], p["state"]),
            "receipt_status": p.get("receipt_status") or None, "billing_status": p["invoice_status"],
            "untaxed": p["amount_untaxed"], "tax": p["amount_tax"], "total": p["amount_total"],
            "created_on": p["create_date"]}


def list_orders(state=None, search=None, limit=200):
    groups = {"rfq": ["draft", "sent", "to approve"], "po": ["purchase", "done"], "cancel": ["cancel"]}
    domain = [["state", "in", groups[state]]] if state in groups else []
    if search:
        domain += ["|", "|", ["name", "ilike", search], ["partner_id.name", "ilike", search],
                   ["origin", "ilike", search]]
    rows = odoo().search_read("purchase.order", domain, ["id"] + PO_FIELDS, limit=limit, order="id desc")
    return [_po_row(p) for p in rows]


def order_detail(po_id):
    o = odoo()
    p = o.read("purchase.order", [po_id], ["id"] + PO_FIELDS + ["picking_ids"])
    if not p:
        return None
    p = p[0]
    tf = _tax_field_name()
    lines = o.search_read("purchase.order.line", [["order_id", "=", po_id]],
                          ["product_id", "name", "product_qty", "qty_received", "qty_invoiced",
                           "price_unit", tf, "price_subtotal", "price_total", "date_planned"])
    tax_ids = sorted({t for l in lines for t in l[tf]})
    tax_names = {t["id"]: t["name"] for t in o.read("account.tax", tax_ids, ["name"])} if tax_ids else {}
    receipts = o.read("stock.picking", p["picking_ids"],
                      ["name", "state", "scheduled_date", "date_done", "backorder_id"]) if p["picking_ids"] else []
    return {**_po_row(p),
            "lines": [{"product": _name(l["product_id"]), "description": l["name"],
                       "quantity": l["product_qty"], "received": l["qty_received"],
                       "billed": l["qty_invoiced"], "unit_price": l["price_unit"],
                       "taxes": [tax_names.get(t, str(t)) for t in l[tf]],
                       "subtotal": l["price_subtotal"], "total": l["price_total"],
                       "expected_arrival": l["date_planned"]} for l in lines],
            "receipts": [{"id": r["id"], "reference": r["name"], "status": PICK_LABELS.get(r["state"], r["state"]),
                          "scheduled": r["scheduled_date"], "done_on": r["date_done"] or None,
                          "backorder_of": _name(r["backorder_id"])} for r in receipts],
            "history": history("purchase.order", po_id)}


def vendors():
    o = odoo()
    partners = o.search_read("res.partner", [["supplier_rank", ">", 0]],
                             ["name", "email", "phone", "city", "state_id", "vat"], order="name")
    ids = [p["id"] for p in partners]
    infos = o.search_read("product.supplierinfo", [["partner_id", "in", ids]],
                          ["partner_id", "product_tmpl_id", "price", "delay"]) if ids else []
    supplies = defaultdict(list)
    for i in infos:
        supplies[i["partner_id"][0]].append({"product": _name(i["product_tmpl_id"]),
                                             "price": i["price"], "lead_days": i["delay"]})
    return [{"id": p["id"], "name": p["name"], "email": p["email"] or None, "phone": p["phone"] or None,
             "city": p["city"] or None, "state": _name(p["state_id"]), "gstin": p["vat"] or None,
             "supplies": supplies[p["id"]]} for p in partners]


# ---------------------------------------------------------------- history / activity
def history(model, res_id, limit=100):
    msgs = odoo().search_read("mail.message", [["model", "=", model], ["res_id", "=", res_id]],
                              ["date", "author_id", "body", "message_type", "subtype_id"],
                              limit=limit, order="date desc")
    return [{"date": m["date"], "author": _name(m["author_id"]), "type": _name(m["subtype_id"]) or m["message_type"],
             "text": strip_html(m["body"])} for m in msgs if strip_html(m["body"])]


def activity_feed(limit=100):
    o = odoo()
    bot_partner = o.read("res.users", [o.uid], ["partner_id"])[0]["partner_id"][0]
    msgs = o.search_read("mail.message", [["model", "in", ["purchase.order", "stock.picking"]]],
                         ["date", "author_id", "body", "model", "res_id", "record_name", "subtype_id"],
                         limit=limit, order="date desc")
    out = []
    for m in msgs:
        text = strip_html(m["body"])
        if not text:
            continue
        out.append({"date": m["date"], "document": m["record_name"],
                    "kind": "Purchase" if m["model"] == "purchase.order" else "Receipt",
                    "res_id": m["res_id"], "author": _name(m["author_id"]),
                    "by_bot": bool(m["author_id"]) and m["author_id"][0] == bot_partner,
                    "type": _name(m["subtype_id"]), "text": text[:400]})
    return out


def open_tasks():
    acts = odoo().search_read("mail.activity", [["res_model", "in", ["purchase.order", "stock.picking"]]],
                              ["summary", "res_name", "res_model", "res_id", "date_deadline", "user_id", "note"],
                              order="date_deadline")
    return [{"id": a["id"], "task": a["summary"], "document": a["res_name"], "res_model": a["res_model"],
             "res_id": a["res_id"], "due": a["date_deadline"], "assigned_to": _name(a["user_id"]),
             "note": strip_html(a["note"])} for a in acts]


# ---------------------------------------------------------------- inventory
def stock_levels():
    o = odoo()
    rules = o.search_read("stock.warehouse.orderpoint", [],
                          ["product_id", "product_min_qty", "product_max_qty", "qty_on_hand"])
    pids = [r["product_id"][0] for r in rules]
    prods = {p["id"]: p for p in o.read("product.product", pids,
                                        ["default_code", "incoming_qty", "virtual_available", "standard_price"])} if pids else {}
    out = []
    for r in rules:
        p = prods[r["product_id"][0]]
        on_hand, incoming, mn = r["qty_on_hand"], p["incoming_qty"], r["product_min_qty"]
        status = "OK" if on_hand >= mn else ("LOW - incoming covers" if on_hand + incoming >= mn else "LOW")
        out.append({"product_id": r["product_id"][0], "code": p["default_code"], "product": _name(r["product_id"]),
                    "on_hand": on_hand, "incoming": incoming, "forecast": p["virtual_available"],
                    "min": mn, "max": r["product_max_qty"], "unit_cost": p["standard_price"],
                    "stock_value": round(on_hand * p["standard_price"], 2), "status": status})
    return sorted(out, key=lambda x: x["code"] or "")


def receipts(state=None, limit=200):
    domain = [["picking_type_code", "=", "incoming"]]
    if state == "open":
        domain.append(["state", "not in", ["done", "cancel"]])
    elif state == "done":
        domain.append(["state", "=", "done"])
    elif state == "late":
        domain += [["state", "not in", ["done", "cancel", "draft"]],
                   ["scheduled_date", "<", f"{date.today().isoformat()} 00:00:00"]]
    rows = odoo().search_read("stock.picking", domain,
                              ["name", "origin", "partner_id", "scheduled_date", "date_done",
                               "state", "backorder_id", "purchase_id"], limit=limit, order="id desc")
    today = date.today()
    return [{"id": r["id"], "reference": r["name"], "po": _name(r["purchase_id"]) or r["origin"],
             "vendor": _name(r["partner_id"]), "scheduled": r["scheduled_date"], "done_on": r["date_done"] or None,
             "status": PICK_LABELS.get(r["state"], r["state"]), "backorder_of": _name(r["backorder_id"]),
             "days_late": max((today - date.fromisoformat(r["scheduled_date"][:10])).days, 0)
             if r["state"] not in ("done", "cancel") and r["scheduled_date"] else 0} for r in rows]


def receipt_detail(picking_id):
    o = odoo()
    r = o.read("stock.picking", [picking_id], ["name", "origin", "partner_id", "scheduled_date",
                                                "date_done", "state", "backorder_id", "purchase_id"])
    if not r:
        return None
    r = r[0]
    moves = o.search_read("stock.move", [["picking_id", "=", picking_id]],
                          ["product_id", "product_uom_qty", "quantity", "state"])
    files = o.search_read("ir.attachment", [["res_model", "=", "stock.picking"], ["res_id", "=", picking_id]],
                          ["name", "mimetype", "create_date"])
    return {"id": r["id"], "reference": r["name"], "po": _name(r["purchase_id"]) or r["origin"],
            "vendor": _name(r["partner_id"]), "scheduled": r["scheduled_date"], "done_on": r["date_done"] or None,
            "status": PICK_LABELS.get(r["state"], r["state"]), "backorder_of": _name(r["backorder_id"]),
            "lines": [{"product": _name(m["product_id"]), "demand": m["product_uom_qty"],
                       "done": m["quantity"], "status": m["state"]} for m in moves],
            "attachments": [{"id": f["id"], "name": f["name"], "type": f["mimetype"]} for f in files],
            "history": history("stock.picking", picking_id)}


# ---------------------------------------------------------------- dashboard
def dashboard_summary(days=30):
    o = odoo()
    by_state = {s: _count("purchase.order", [["state", "=", s]])
                for s in ["draft", "sent", "to approve", "purchase", "done", "cancel"]}
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    created = o.search_read("purchase.order", [["create_date", ">=", since]], ["create_date"])
    confirmed = o.search_read("purchase.order", [["state", "in", ["purchase", "done"]]],
                              ["amount_total", "date_approve", "partner_id", "origin"])
    trend = {(date.today() - timedelta(days=i)).isoformat(): {"rfqs_created": 0, "pos_confirmed": 0, "spend": 0.0}
             for i in range(days - 1, -1, -1)}
    for p in created:
        d = p["create_date"][:10]
        if d in trend:
            trend[d]["rfqs_created"] += 1
    spend_by_vendor = defaultdict(float)
    for p in confirmed:
        spend_by_vendor[_name(p["partner_id"])] += p["amount_total"]
        d = (p["date_approve"] or "")[:10]
        if d in trend:
            trend[d]["pos_confirmed"] += 1
            trend[d]["spend"] += p["amount_total"]

    stock = stock_levels()
    late = receipts("late")
    return {
        "purchase": {
            "rfqs_draft": by_state["draft"], "rfqs_sent": by_state["sent"],
            "to_approve": by_state["to approve"], "pos_confirmed": by_state["purchase"] + by_state["done"],
            "cancelled": by_state["cancel"],
            "uc1_rfqs": _count("purchase.order", [["origin", "=like", "UC1 %"]]),
            "reorder_rfqs": _count("purchase.order", [["origin", "=like", "UC2 REORDER%"]]),
            "total_spend": round(sum(p["amount_total"] for p in confirmed), 2),
            "spend_by_vendor": [{"vendor": v, "spend": round(s, 2)}
                                for v, s in sorted(spend_by_vendor.items(), key=lambda x: -x[1])],
        },
        "inventory": {
            "receipts_open": _count("stock.picking", [["picking_type_code", "=", "incoming"],
                                                      ["state", "not in", ["done", "cancel"]]]),
            "receipts_done": _count("stock.picking", [["picking_type_code", "=", "incoming"], ["state", "=", "done"]]),
            "backorders_open": _count("stock.picking", [["picking_type_code", "=", "incoming"],
                                                        ["backorder_id", "!=", False],
                                                        ["state", "not in", ["done", "cancel"]]]),
            "late_deliveries": len(late),
            "products_low": sum(1 for s in stock if s["status"] != "OK"),
            "stock_value": round(sum(s["stock_value"] for s in stock), 2),
            "stock": stock,
        },
        "trend": [{"day": d, **v} for d, v in trend.items()],
        "late": late,
        "tasks": open_tasks(),
    }

import base64

# Only documents attached to receipts / purchase orders can be downloaded from the portal
ATTACHMENT_MODELS = ["stock.picking", "purchase.order"]


def attachment_file(att_id):
    rows = odoo().search_read(
        "ir.attachment",
        [["id", "=", att_id], ["res_model", "in", ATTACHMENT_MODELS]],
        ["name", "mimetype", "datas"],
        limit=1,
    )
    if not rows:
        return None
    a = rows[0]
    return a["name"], a.get("mimetype") or "application/octet-stream", base64.b64decode(a["datas"] or "")
# ---- Products on each order in the list (one extra call for all orders)
_list_orders_base = list_orders


# ---- Products on each order in the list + search by product name / code
_list_orders_base = list_orders


def _product_order_ids(search):
    lines = odoo().search_read("purchase.order.line",
                               ["|", ["product_id.name", "ilike", search],
                                ["product_id.default_code", "ilike", search]],
                               ["order_id"])
    return {l["order_id"][0] for l in lines}


def list_orders(state=None, search=None, limit=200):
    rows = _list_orders_base(state=state, search=search, limit=limit)
    if search:
        found = {r["id"] for r in rows}
        extra_ids = _product_order_ids(search) - found
        if extra_ids:
            rows += [r for r in _list_orders_base(state=state, search=None, limit=limit) if r["id"] in extra_ids]
            rows.sort(key=lambda r: r["id"], reverse=True)

    ids = [r["id"] for r in rows]
    by_order = {}
    if ids:
        lines = odoo().search_read("purchase.order.line",
                                   [["order_id", "in", ids], ["product_id", "!=", False]],
                                   ["order_id", "product_id", "product_qty"])
        for l in lines:
            full = l["product_id"][1]
            code = full.split("]")[0].strip("[") if full.startswith("[") else ""
            name = full.split("] ", 1)[1] if full.startswith("[") and "] " in full else full
            by_order.setdefault(l["order_id"][0], []).append({"code": code, "name": name, "qty": l["product_qty"]})
    for r in rows:
        r["products"] = by_order.get(r["id"], [])
    return rows
# ---- Dashboard numbers for a chosen period (dates are IST, Odoo stores UTC)
from datetime import datetime as _dt, time as _time

_IST = timedelta(hours=5, minutes=30)
_FMT = "%Y-%m-%d %H:%M:%S"


def _utc_range(d_from, d_to):
    start = _dt.combine(d_from, _time.min) - _IST
    end = _dt.combine(d_to + timedelta(days=1), _time.min) - _IST
    return start.strftime(_FMT), end.strftime(_FMT)


def _ist_day(utc_text):
    return (_dt.strptime(utc_text[:19], _FMT) + _IST).date().isoformat()


def dashboard_period(date_from, date_to):
    o = odoo()
    f, t = date.fromisoformat(date_from), date.fromisoformat(date_to)
    s, e = _utc_range(f, t)

    created = o.search_read("purchase.order", [["create_date", ">=", s], ["create_date", "<", e]],
                            ["state", "create_date"])
    confirmed = o.search_read("purchase.order", [["state", "in", ["purchase", "done"]],
                                                 ["date_approve", ">=", s], ["date_approve", "<", e]],
                              ["amount_total", "date_approve", "partner_id"])
    received = _count("stock.picking", [["picking_type_code", "=", "incoming"], ["state", "=", "done"],
                                        ["date_done", ">=", s], ["date_done", "<", e]])

    trend = {(f + timedelta(days=i)).isoformat(): {"rfqs_created": 0, "pos_confirmed": 0, "spend": 0.0}
             for i in range((t - f).days + 1)}
    for p in created:
        d = _ist_day(p["create_date"])
        if d in trend:
            trend[d]["rfqs_created"] += 1
    spend_by_vendor = defaultdict(float)
    for p in confirmed:
        spend_by_vendor[_name(p["partner_id"])] += p["amount_total"]
        d = _ist_day(p["date_approve"]) if p["date_approve"] else ""
        if d in trend:
            trend[d]["pos_confirmed"] += 1
            trend[d]["spend"] += p["amount_total"]

    return {
        "purchase": {
            "rfqs_draft": sum(1 for p in created if p["state"] == "draft"),
            "rfqs_sent": sum(1 for p in created if p["state"] == "sent"),
            "rfqs_created": len(created),
            "pos_confirmed": len(confirmed),
            "total_spend": round(sum(p["amount_total"] for p in confirmed), 2),
            "spend_by_vendor": [{"vendor": v, "spend": round(x, 2)}
                                for v, x in sorted(spend_by_vendor.items(), key=lambda i: -i[1])],
        },
        "inventory": {"receipts_done": received},
        "trend": [{"day": d, **v} for d, v in trend.items()],
    }
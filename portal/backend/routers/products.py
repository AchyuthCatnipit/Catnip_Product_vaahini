"""Product page: stock now, stock history, vendors and prices, open orders, recent movements."""
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException

from ..security import get_current_user
from ..services.odoo_data import odoo

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/products", tags=["products"],dependencies=[Depends(allow("inventory.view"))])
FMT = "%Y-%m-%d %H:%M:%S"
IST = timedelta(hours=5, minutes=30)
PO_STATE = {"draft": "RFQ", "sent": "RFQ Sent", "purchase": "Purchase Order"}


def _n(v):
    return v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else ""


def _ist_day(utc_text):
    return (datetime.strptime(utc_text[:19], FMT) + IST).date()


@router.get("/{pid}")
def product_page(pid: int, days: int = 90, user=Depends(get_current_user)):
    o = odoo()
    days = max(7, min(days, 365))
    found = o.search_read("product.product", [["id", "=", pid]],
                          ["default_code", "name", "uom_id", "standard_price", "qty_available", "incoming_qty",
                           "virtual_available", "product_tmpl_id"], limit=1)
    if not found:
        raise HTTPException(404, "Product not found")
    pr = found[0]
    op = o.search_read("stock.warehouse.orderpoint", [["product_id", "=", pid]],
                       ["product_min_qty", "product_max_qty"], limit=1)
    mn = op[0]["product_min_qty"] if op else 0
    mx = op[0]["product_max_qty"] if op else 0
    on_hand, incoming = pr["qty_available"], pr["incoming_qty"]

    # Vendors and prices
    infos = o.search_read("product.supplierinfo", [["product_tmpl_id", "=", pr["product_tmpl_id"][0]]],
                          ["partner_id", "price", "delay", "min_qty"])
    vendors = []
    for inf in infos:
        vid = inf["partner_id"][0]
        last = o.search_read("purchase.order.line",
                             [["product_id", "=", pid], ["partner_id", "=", vid], ["order_id.state", "in", ["purchase", "done"]]],
                             ["price_unit", "order_id"], limit=1, order="id desc")
        vendors.append({"id": inf["id"], "vendor_id": vid, "vendor": _n(inf["partner_id"]), "price": inf["price"],
                        "lead_days": inf["delay"], "min_qty": inf["min_qty"], "tags": [],
                        "last_paid": last[0]["price_unit"] if last else None,
                        "last_po": _n(last[0]["order_id"]) if last else None})
    if vendors:
        min(vendors, key=lambda v: (v["price"], v["lead_days"]))["tags"].append("Cheapest")
        min(vendors, key=lambda v: (v["lead_days"], v["price"]))["tags"].append("Fastest")
    vendors.sort(key=lambda v: (v["price"], v["lead_days"]))

    # Open orders (not yet fully received)
    lines = o.search_read("purchase.order.line",
                          [["product_id", "=", pid], ["order_id.state", "in", ["draft", "sent", "purchase"]]],
                          ["order_id", "partner_id", "product_qty", "qty_received", "date_planned", "price_unit"],
                          order="id desc")
    states = {}
    if lines:
        for po in o.read("purchase.order", list({l["order_id"][0] for l in lines}), ["state"]):
            states[po["id"]] = po["state"]
    open_orders = [{"id": l["id"], "po_id": l["order_id"][0], "po": _n(l["order_id"]), "vendor": _n(l["partner_id"]),
                    "state": PO_STATE.get(states.get(l["order_id"][0]), ""), "qty": l["product_qty"],
                    "received": l["qty_received"], "expected": l["date_planned"], "price": l["price_unit"]}
                   for l in lines if l["qty_received"] < l["product_qty"]]

    # Stock movements in / out over the period
    since = (datetime.utcnow() - timedelta(days=days)).strftime(FMT)
    base = [["product_id", "=", pid], ["state", "=", "done"], ["date", ">=", since]]
    ins = o.search_read("stock.move", base + [["location_dest_id.usage", "=", "internal"], ["location_id.usage", "!=", "internal"]],
                        ["date", "quantity", "reference"], order="date desc")
    outs = o.search_read("stock.move", base + [["location_id.usage", "=", "internal"], ["location_dest_id.usage", "!=", "internal"]],
                         ["date", "quantity", "reference"], order="date desc")

    net = defaultdict(float)
    for m in ins:
        net[_ist_day(m["date"])] += m["quantity"]
    for m in outs:
        net[_ist_day(m["date"])] -= m["quantity"]
    today = (datetime.utcnow() + IST).date()
    start = today - timedelta(days=days - 1)
    balance = on_hand - sum(v for k, v in net.items() if k >= start)
    history = []
    for i in range(days):
        day = start + timedelta(days=i)
        balance += net.get(day, 0)
        history.append({"day": day.isoformat(), "stock": round(balance, 2)})

    moves = sorted([{"date": m["date"], "type": "In", "qty": m["quantity"], "reference": m["reference"] or ""} for m in ins] +
                   [{"date": m["date"], "type": "Out", "qty": m["quantity"], "reference": m["reference"] or ""} for m in outs],
                   key=lambda x: x["date"], reverse=True)[:40]

    return {
        "product": {"id": pr["id"], "code": pr.get("default_code") or "", "name": pr["name"], "uom": _n(pr["uom_id"]),
                    "cost": pr["standard_price"]},
        "stock": {"on_hand": on_hand, "incoming": incoming, "forecast": pr["virtual_available"], "min": mn, "max": mx,
                  "value": round(on_hand * pr["standard_price"], 2),
                  "status": "LOW" if mn and on_hand < mn else "OK"},
        "vendors": vendors,
        "open_orders": open_orders,
        "history": history,
        "moves": [{"id": i, **m} for i, m in enumerate(moves)],
    }
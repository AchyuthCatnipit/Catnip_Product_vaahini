"""Vendor page: profile, delivery performance, challan issues, prices vs other vendors, orders."""
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from ..security import get_current_user
from ..services import local_data
from ..services.odoo_data import odoo
from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/vendors", tags=["vendors"],dependencies=[Depends(allow("purchase.view"))])
FMT = "%Y-%m-%d %H:%M:%S"
PO_STATE = {"draft": "RFQ", "sent": "RFQ Sent", "to approve": "To Approve", "purchase": "Purchase Order",
            "done": "Locked", "cancel": "Cancelled"}
PICK_STATE = {"draft": "Draft", "waiting": "Waiting", "confirmed": "Waiting", "assigned": "Ready",
              "done": "Done", "cancel": "Cancelled"}


def _n(v):
    return v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else ""


def _days(a, b):
    return (datetime.strptime(a[:19], FMT) - datetime.strptime(b[:19], FMT)).days


@router.get("/{vid}")
def vendor_page(vid: int, user=Depends(get_current_user)):
    o = odoo()
    found = o.search_read("res.partner", [["id", "=", vid]],
                          ["name", "email", "phone", "city", "state_id", "vat"], limit=1)
    if not found:
        raise HTTPException(404, "Vendor not found")
    p = found[0]

    # Orders
    pos = o.search_read("purchase.order", [["partner_id", "=", vid]],
                        ["name", "state", "amount_total", "date_order", "date_approve", "origin", "receipt_status"],
                        order="id desc")
    states = Counter(x["state"] for x in pos)
    confirmed = [x for x in pos if x["state"] in ("purchase", "done")]
    open_orders = [x for x in confirmed if x.get("receipt_status") != "full"]

    # Deliveries (receipts)
    now = datetime.utcnow().strftime(FMT)
    picks = o.search_read("stock.picking", [["partner_id", "=", vid], ["picking_type_code", "=", "incoming"]],
                          ["name", "state", "scheduled_date", "date_done", "origin"], order="id desc")
    done = [x for x in picks if x["state"] == "done" and x["date_done"] and x["scheduled_date"]]
    late_days = [max(_days(x["date_done"], x["scheduled_date"]), 0) for x in done]
    on_time = sum(1 for x in done if x["date_done"][:10] <= x["scheduled_date"][:10])
    late_open = [x for x in picks if x["state"] not in ("done", "cancel") and x["scheduled_date"] and x["scheduled_date"] < now]

    reminders = o.call("mail.message", "search_count",
                       [["model", "=", "purchase.order"], ["res_id", "in", [x["id"] for x in pos] or [0]],
                        ["body", "ilike", "Delivery reminder sent"]])

    # Challan issues found by the AI checks
    docs = [d for d in local_data.challans()["documents"] if (d.get("vendor") or "").lower() == p["name"].lower()]
    issues = Counter()
    for d in docs:
        for i in d.get("issues") or []:
            issues["DUPLICATE" if "Same document" in i else i] += 1

    # Prices vs other vendors
    infos = o.search_read("product.supplierinfo", [["partner_id", "=", vid]],
                          ["product_tmpl_id", "price", "delay", "min_qty"])
    prices = []
    for inf in infos:
        tmpl = inf["product_tmpl_id"][0]
        others = o.search_read("product.supplierinfo", [["product_tmpl_id", "=", tmpl], ["partner_id", "!=", vid]],
                               ["partner_id", "price"])
        best = min(others, key=lambda x: x["price"]) if others else None
        last = o.search_read("purchase.order.line",
                             [["partner_id", "=", vid], ["product_id.product_tmpl_id", "=", tmpl],
                              ["order_id.state", "in", ["purchase", "done"]]],
                             ["price_unit", "order_id"], limit=1, order="id desc")
        diff = round((inf["price"] - best["price"]) / best["price"] * 100, 1) if best and best["price"] else None
        prices.append({
            "id": inf["id"], "product": _n(inf["product_tmpl_id"]), "price": inf["price"], "lead_days": inf["delay"],
            "min_qty": inf["min_qty"],
            "last_paid": last[0]["price_unit"] if last else None, "last_po": _n(last[0]["order_id"]) if last else None,
            "best_other": best["price"] if best else None, "best_vendor": _n(best["partner_id"]) if best else None,
            "diff_pct": diff,
        })

    return {
        "vendor": {"id": p["id"], "name": p["name"], "email": p.get("email") or "", "phone": p.get("phone") or "",
                   "city": p.get("city") or "", "state": _n(p.get("state_id")), "gstin": p.get("vat") or ""},
        "stats": {
            "pos_total": len(pos), "rfqs": states["draft"] + states["sent"], "confirmed": len(confirmed),
            "cancelled": states["cancel"], "spend": round(sum(x["amount_total"] for x in confirmed), 2),
            "open_orders": len(open_orders),
            "deliveries_done": len(done), "on_time": on_time,
            "on_time_pct": round(on_time / len(done) * 100) if done else None,
            "avg_late_days": round(sum(d for d in late_days if d > 0) / max(1, sum(1 for d in late_days if d > 0)), 1),
            "late_open": len(late_open), "reminders": reminders,
            "short": issues["SHORT"], "excess": issues["EXCESS"], "wrong": issues["WRONG PRODUCT"],
            "duplicate": issues["DUPLICATE"], "challans": len(docs),
        },
        "prices": prices,
        "orders": [{"id": x["id"], "name": x["name"], "state": PO_STATE.get(x["state"], x["state"]),
                    "total": x["amount_total"], "date": x["date_approve"] or x["date_order"], "origin": x["origin"] or "",
                    "receipt_status": x.get("receipt_status") or ""} for x in pos[:30]],
        "deliveries": [{"id": x["id"], "name": x["name"], "origin": x["origin"] or "", "scheduled": x["scheduled_date"],
                        "done": x["date_done"], "status": PICK_STATE.get(x["state"], x["state"]),
                        "late_days": (max(_days(x["date_done"], x["scheduled_date"]), 0)
                                      if x["state"] == "done" and x["date_done"] and x["scheduled_date"]
                                      else (max(_days(now, x["scheduled_date"]), 0)
                                            if x["state"] not in ("done", "cancel") and x["scheduled_date"] else 0))}
                       for x in picks[:30]],
    }

# ---------------------------------------------------------------- Vendor ranking
def _clamp(x):
    return max(0.0, min(100.0, x))


def _score_parts(d):
    s = d.get("stats") or {}
    on_time = s.get("on_time_pct")
    delivery = None
    if on_time is not None:
        delivery = _clamp(on_time - min((s.get("avg_late_days") or 0) * 2, 20) - min((s.get("late_open") or 0) * 5, 30))
    issues = sum(int(s.get(k) or 0) for k in ("short", "excess", "wrong", "duplicate"))
    receipts = len(d.get("deliveries") or []) or int(s.get("confirmed") or 0)
    quality = _clamp(100 - 100 * issues / receipts) if receipts else None
    diffs = [p["diff_pct"] for p in (d.get("prices") or []) if p.get("diff_pct") is not None]
    avg_diff = round(sum(diffs) / len(diffs), 1) if diffs else None
    price = _clamp(70 - avg_diff * 2.5) if avg_diff is not None else None
    parts = [(delivery, 0.4), (quality, 0.3), (price, 0.3)]
    used = [(v, w) for v, w in parts if v is not None]
    score = round(sum(v * w for v, w in used) / sum(w for _, w in used)) if used else None
    return {"delivery": None if delivery is None else round(delivery), "quality": None if quality is None else round(quality),
            "price": None if price is None else round(price), "score": score, "issues": issues, "receipts": receipts,
            "avg_price_diff_pct": avg_diff}


@router.get("")
def vendor_ranking(user=Depends(get_current_user)):
    o = odoo()
    rows = []
    for v in o.search_read("res.partner", [["supplier_rank", ">", 0]], ["id", "name"], order="name"):
        try:
            d = vendor_page(v["id"], user)
        except Exception:
            continue
        s = d.get("stats") or {}
        parts = _score_parts(d)
        rows.append({"id": v["id"], "vendor": v["name"], "spend": s.get("spend") or 0, "pos": s.get("pos_total") or 0,
                     "open_orders": s.get("open_orders") or 0, "on_time_pct": s.get("on_time_pct"),
                     "avg_late_days": s.get("avg_late_days"), "late_open": s.get("late_open") or 0,
                     "short": s.get("short") or 0, "excess": s.get("excess") or 0, "wrong": s.get("wrong") or 0,
                     "duplicate": s.get("duplicate") or 0, "products": len(d.get("prices") or []),
                     **parts, "badges": []})

    scored = [r for r in rows if r["score"] is not None]
    if scored:
        max(scored, key=lambda r: (r["score"], r["spend"]))["badges"].append("Best overall")
    priced = [r for r in rows if r["avg_price_diff_pct"] is not None]
    if priced:
        min(priced, key=lambda r: r["avg_price_diff_pct"])["badges"].append("Best price")
    delivered = [r for r in rows if r["delivery"] is not None and r["receipts"] > 0]
    if delivered:
        max(delivered, key=lambda r: (r["delivery"], r["receipts"]))["badges"].append("Most reliable")
    for r in scored:
        if r["score"] < 60:
            r["badges"].append("Needs attention")

    rows.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), -r["spend"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i if r["score"] is not None else None
    return rows
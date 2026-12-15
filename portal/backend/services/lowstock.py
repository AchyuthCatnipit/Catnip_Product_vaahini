"""Low-stock alerts with vendor recommendations, and the human 'Confirm order' step (UC2 -> UC1)."""
import json
import math
import sys
import threading
import time
from datetime import date, datetime, timedelta

from ..config import ROOT

for sub in ("vaahini-grn", "vaahini-po"):
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)

import grn_library as gl  # noqa: E402
import po_library  # noqa: E402
import reorder  # noqa: E402

ACTION_LOG = ROOT / "logs" / "portal_actions.jsonl"
_lock = threading.Lock()
_cache = {"at": 0.0, "data": None}
CACHE_SECONDS = 30


def _lines(odoo, product_id, states):
    return odoo.search_read("purchase.order.line",
                            [["product_id", "=", product_id], ["order_id.state", "in", states]],
                            ["id", "product_qty", "order_id", "partner_id"])


def _vendors(odoo, product_id, qty):
    tmpl = odoo.read("product.product", [product_id], ["product_tmpl_id"])[0]["product_tmpl_id"][0]
    infos = odoo.search_read("product.supplierinfo", [["product_tmpl_id", "=", tmpl]],
                             ["partner_id", "price", "delay", "min_qty"])
    out = []
    for i in infos:
        vid = i["partner_id"][0]
        last = odoo.search_read("purchase.order.line",
                                [["product_id", "=", product_id], ["partner_id", "=", vid],
                                 ["order_id.state", "in", ["purchase", "done"]]],
                                ["price_unit", "order_id"], limit=1, order="id desc")
        out.append({
            "vendor_id": vid, "vendor": i["partner_id"][1], "price": i["price"], "lead_days": i["delay"],
            "min_qty": i["min_qty"], "estimate": round(i["price"] * qty, 2),
            "last_price": last[0]["price_unit"] if last else None,
            "last_po": last[0]["order_id"][1] if last else None, "tags": [],
        })
    if out:
        cheapest = min(out, key=lambda v: (v["price"], v["lead_days"]))
        fastest = min(out, key=lambda v: (v["lead_days"], v["price"]))
        cheapest["tags"].append("Cheapest")
        fastest["tags"].append("Fastest")
    return sorted(out, key=lambda v: (v["price"], v["lead_days"]))


def alerts(force=False):
    """Products below minimum that still need a human to choose a vendor."""
    if not force and _cache["data"] is not None and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    odoo = gl._client()
    out = []
    for p in reorder.check_stock_levels():
        have = p["on_hand"] + p["incoming"]
        if have >= p["min"]:
            continue
        sent = sum(l["product_qty"] for l in _lines(odoo, p["product_id"], ["sent"]))
        if have + sent >= p["min"]:
            continue  # already asked a vendor - waiting for the quotation
        drafts = _lines(odoo, p["product_id"], ["draft"])
        qty = max(math.ceil(p["max"] - have - sent), 1)
        out.append({
            "product_id": p["product_id"], "code": p["code"], "product": p["product"],
            "on_hand": p["on_hand"], "incoming": p["incoming"], "min": p["min"], "max": p["max"],
            "suggested_qty": qty,
            "drafts": [{"rfq": d["order_id"][1], "vendor": d["partner_id"][1], "qty": d["product_qty"]} for d in drafts],
            "vendors": _vendors(odoo, p["product_id"], qty),
        })
    _cache.update(at=time.time(), data=out)
    return out


def confirm(product_id, vendor_id, qty, user):
    if qty <= 0:
        raise ValueError("Quantity must be more than 0")
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Another order is being processed - try again in a moment")
    try:
        odoo = gl._client()
        prod = odoo.read("product.product", [product_id], ["default_code", "display_name"])[0]
        vendors = {v["vendor_id"]: v for v in _vendors(odoo, product_id, qty)}
        if vendor_id not in vendors:
            raise ValueError("This vendor does not supply this product")
        v = vendors[vendor_id]
        by = f"{user.full_name} ({user.email}) via VAAHINI portal"
        prefix = f"UC2 LOWSTOCK {datetime.now().strftime('%Y%m%d-%H%M%S')}"
        origin = f"{prefix} {prod['default_code']}"

        po_id, replaced = None, []
        for line in _lines(odoo, product_id, ["draft"]):
            order_id, order_name = line["order_id"]
            if po_id is None and line["partner_id"][0] == vendor_id:
                odoo.write("purchase.order.line", [line["id"]], {"product_qty": qty, "price_unit": v["price"]})
                odoo.write("purchase.order", [order_id], {"origin": origin})
                po_id = order_id
                continue
            n_lines = len(odoo.read("purchase.order", [order_id], ["order_line"])[0]["order_line"])
            if n_lines <= 1:
                odoo.call("purchase.order", "button_cancel", [order_id])
                replaced.append(order_name)
            else:
                odoo.call("purchase.order.line", "unlink", [line["id"]])
                replaced.append(f"{order_name} (line removed)")
            odoo.call("purchase.order", "message_post", [order_id],
                      body=f"<p>Low-stock order for {prod['display_name']} placed with <b>{v['vendor']}</b> "
                           f"instead - decided by {by}.</p>",
                      message_type="comment", subtype_xmlid="mail.mt_note")

        if po_id is None:
            po_id = odoo.create("purchase.order", {
                "partner_id": vendor_id, "company_id": odoo.company_id, "origin": origin,
                "order_line": [(0, 0, {
                    "product_id": product_id, "product_qty": qty, "price_unit": v["price"],
                    "date_planned": f"{date.today() + timedelta(days=v['lead_days'] or 3)} 10:00:00",
                })],
            })

        odoo.call("purchase.order", "message_post", [po_id],
                  body=f"<p><b>Low-stock order confirmed</b> - {prod['display_name']} x {qty:g} from "
                       f"<b>{v['vendor']}</b> @ Rs {v['price']:g}. Decided by {by}.</p>",
                  message_type="comment", subtype_xmlid="mail.mt_note")

        try:  # close the bot's "Review replenishment RFQ" task in Odoo
            acts = odoo.search_read("mail.activity",
                                    [["res_model", "=", "purchase.order"], ["summary", "ilike", "replenishment"]],
                                    ["id"])
            if acts:
                odoo.call("mail.activity", "action_feedback", [a["id"] for a in acts],
                          feedback=f"Vendor chosen via VAAHINI portal: {v['vendor']}")
        except Exception:
            pass

        sent = po_library.send_rfqs(origin_prefix=prefix)
        po = odoo.read("purchase.order", [po_id], ["name", "amount_total"])[0]

        ACTION_LOG.parent.mkdir(exist_ok=True)
        with ACTION_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "user": user.email,
                                 "flow": "lowstock", "product": prod["default_code"], "vendor": v["vendor"],
                                 "qty": qty, "rfq": po["name"], "replaced": replaced}) + "\n")
        _cache["data"] = None
        return {"rfq": po["name"], "vendor": v["vendor"], "qty": qty, "amount_total": po["amount_total"],
                "sent": sent, "replaced": replaced}
    finally:
        _lock.release()
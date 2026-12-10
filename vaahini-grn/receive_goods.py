"""Use Case 2 - Steps 6 & 7: prepare goods receipts, then receive in Odoo after warehouse approval."""
import base64
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import grn_library as gl  # noqa: E402

READY = {"matched", "exception"}


def _code(product_name):
    m = re.match(r"\[([^\]]+)\]", product_name or "")
    return m.group(1) if m else ""


def _set_status(doc_id, status, **extra):
    registry = gl._load_registry()
    for e in registry:
        if e["doc_id"] == doc_id:
            e.update(status=status, **extra)
    gl._save_registry(registry)


def _po_note(odoo, po_name, body):
    po = odoo.search_read("purchase.order", [["name", "=", po_name]], ["id"], limit=1)
    if po:
        odoo.call("purchase.order", "message_post", [po[0]["id"]], body=body,
                  message_type="comment", subtype_xmlid="mail.mt_note")


# ---------------------------------------------------------------- Step 6: prepare
def prepare_receipts():
    """Build a receipt proposal for every matched / exception challan."""
    odoo = gl._client()
    proposals = []
    for e in gl._load_registry():
        if e["status"] not in READY:
            continue
        res = json.loads(Path(e["validated_file"]).read_text(encoding="utf-8"))
        prop = {"doc_id": e["doc_id"], "challan_no": res["challan_no"], "po": res["po"],
                "vendor": res["vendor"], "file": e["file"], "issues": res["issues"],
                "action": "receive", "reason": "", "picking_id": None, "picking": None,
                "lines": [], "rejected_items": []}

        if not res["lines"] or any("MISMATCH" in i for i in res["issues"]):
            prop.update(action="manual review", reason="; ".join(res["issues"]))
            proposals.append(prop)
            continue

        po = odoo.search_read("purchase.order", [["name", "=", res["po"]]], ["id"], limit=1)[0]
        pick = odoo.search_read("stock.picking",
                                [["purchase_id", "=", po["id"]], ["picking_type_code", "=", "incoming"],
                                 ["state", "not in", ["done", "cancel"]]],
                                ["id", "name"], limit=1, order="id")
        if not pick:
            prop.update(action="manual review", reason="No open receipt in Odoo for this PO")
            proposals.append(prop)
            continue
        pick = pick[0]
        moves = odoo.search_read("stock.move", [["picking_id", "=", pick["id"]],
                                                ["state", "not in", ["done", "cancel"]]],
                                 ["id", "purchase_line_id"])
        move_by_line = {m["purchase_line_id"][0]: m["id"] for m in moves if m["purchase_line_id"]}

        for l in res["lines"]:
            if l["status"] == "WRONG PRODUCT":
                prop["rejected_items"].append({"item": l["challan_item"], "qty": l["delivered"],
                                               "note": "Not on PO - return to vendor"})
                continue
            accept = min(l["delivered"], l["pending"])
            ret = max(l["delivered"] - l["pending"], 0)
            note = {"OK": "Accept all",
                    "SHORT": f"Accept {accept:g}, backorder {l['pending'] - accept:g}",
                    "EXCESS": f"Accept {accept:g}, return {ret:g} to vendor",
                    "NOT DELIVERED": f"Backorder {l['pending']:g}"}[l["status"]]
            prop["lines"].append({"product": l["po_product"], "code": _code(l["po_product"]),
                                  "move_id": move_by_line.get(l.get("po_line_id")),
                                  "pending": l["pending"], "delivered": l["delivered"],
                                  "accept": accept, "return_qty": ret,
                                  "status": l["status"], "note": note})
        prop.update(picking_id=pick["id"], picking=pick["name"])
        proposals.append(prop)
    return proposals


def apply_adjustments(proposals, rejects, adjustments):
    """Warehouse changes: reject whole challans, or set a counted quantity ('CHALLAN:CODE=QTY')."""
    rejects = {r.strip() for r in rejects or []}
    for p in proposals:
        if p["challan_no"] in rejects:
            p.update(action="reject", reason="Rejected by warehouse")
    for adj in adjustments or []:
        try:
            left, qty = adj.split("=")
            challan, code = left.rsplit(":", 1)
            qty = float(qty)
        except ValueError:
            raise ValueError(f"Bad --adjust value '{adj}'. Use CHALLAN:CODE=QTY")
        for p in proposals:
            if p["challan_no"] == challan:
                for l in p["lines"]:
                    if l["code"].upper() == code.upper():
                        l["accept"] = max(0.0, min(qty, l["pending"]))
                        l["note"] = f"Warehouse counted {qty:g}; accept {l['accept']:g}"
    return proposals


# ---------------------------------------------------------------- Step 7: receive in Odoo
def receive(prop, decided_by):
    """Set accepted quantities, validate the receipt (backorder for the rest), attach the challan."""
    odoo = gl._client()
    for l in prop["lines"]:
        if l["move_id"]:
            odoo.write("stock.move", [l["move_id"]],
                       {"quantity": l["accept"], "picked": l["accept"] > 0})
    if not any(l["accept"] > 0 for l in prop["lines"]):
        return reject(prop, decided_by, "Nothing to accept on this challan")

    odoo.call("stock.picking", "button_validate", [prop["picking_id"]],
              context={"skip_backorder": True})     # rest becomes a backorder automatically
    state = odoo.read("stock.picking", [prop["picking_id"]], ["state"])[0]["state"]
    back = odoo.search_read("stock.picking", [["backorder_id", "=", prop["picking_id"]]],
                            ["name"], limit=1)
    backorder = back[0]["name"] if back else "-"

    path = Path(prop["file"])
    if path.exists():
        odoo.create("ir.attachment", {"name": path.name, "res_model": "stock.picking",
                                      "res_id": prop["picking_id"],
                                      "datas": base64.b64encode(path.read_bytes()).decode()})

    rows = "<br/>".join(f"{l['product']}: delivered {l['delivered']:g}, accepted {l['accept']:g}"
                        f" ({l['note']})" for l in prop["lines"])
    rejected = "<br/>".join(f"{r['item']} x {r['qty']:g} - {r['note']}" for r in prop["rejected_items"])
    _po_note(odoo, prop["po"],
             f"<p><b>Goods received</b> - challan {prop['challan_no']}, receipt {prop['picking']} "
             f"({state}). Confirmed by {decided_by} (VAAHINI bot).</p><p>{rows}</p>"
             + (f"<p><b>Rejected / return to vendor:</b><br/>{rejected}</p>" if rejected else "")
             + f"<p>Backorder: {backorder}</p>")
    _set_status(prop["doc_id"], "received" if state == "done" else "receipt_error",
                receipt=prop["picking"], backorder=backorder)
    return {"challan_no": prop["challan_no"], "po": prop["po"], "receipt": prop["picking"],
            "state": state, "backorder": backorder, "result": "RECEIVED" if state == "done" else "ERROR"}


def reject(prop, decided_by, reason):
    odoo = gl._client()
    _po_note(odoo, prop["po"], f"<p><b>Challan {prop['challan_no']} not received</b> - {reason}. "
                               f"Decision by {decided_by} (VAAHINI bot).</p>")
    status = "manual_review" if prop["action"] == "manual review" else "rejected"
    _set_status(prop["doc_id"], status, reason=reason)
    return {"challan_no": prop["challan_no"], "po": prop["po"], "receipt": prop["picking"] or "-",
            "state": "-", "backorder": "-", "result": status.upper()}


def stock_on_hand(codes):
    odoo = gl._client()
    found = odoo.search_read("product.product", [["default_code", "in", list(codes)]],
                             ["default_code", "qty_available"], order="default_code")
    return {p["default_code"]: p["qty_available"] for p in found}
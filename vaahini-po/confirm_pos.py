"""Use Case 1 - Step 8: apply the approved supplier selection in Odoo."""
from shared.odoo_client import OdooClient

_odoo = None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


def _po_template(odoo):
    """Odoo's 'Purchase Order' email template (not the RFQ or reminder one)."""
    found = odoo.search_read("mail.template",
                             [["model", "=", "purchase.order"],
                              ["name", "ilike", "Purchase Order"],
                              ["name", "not ilike", "Quotation"],
                              ["name", "not ilike", "Reminder"]],
                             ["id", "name"], limit=1)
    return found[0]["id"] if found else None


def _note(odoo, po_id, text):
    odoo.call("purchase.order", "message_post", [po_id], body=text,
              message_type="comment", subtype_xmlid="mail.mt_note")

def close_approval_activities():
    """Mark the manager's 'Approve supplier selection' To-Do as done (approval came via workflow)."""
    odoo = _client()
    closed = 0
    try:
        acts = odoo.search_read("mail.activity",
                                [["res_model", "=", "purchase.order"],
                                 ["summary", "ilike", "Approve supplier selection"]], ["id"])
        for a in acts:
            odoo.call("mail.activity", "action_feedback", [a["id"]],
                      feedback="Approved via VAAHINI approval workflow")
            closed += 1
    except Exception as e:
        print(f"  (could not close approval activity: {e})")
    return closed


def apply_supplier_decision(selection, all_rfq_names):
    """Confirm winning RFQs (only the selected lines) and cancel the others."""
    odoo = _client()
    keep = {}
    for s in selection:
        keep.setdefault(s["rfq"], set()).add(s["line_id"])
    template = _po_template(odoo)
    results = []

    for name in sorted(all_rfq_names):
        po = odoo.search_read("purchase.order", [["name", "=", name]],
                              ["id", "state", "partner_id", "order_line"], limit=1)
        if not po:
            results.append({"rfq": name, "vendor": "-", "action": "NOT FOUND"})
            continue
        po = po[0]
        vendor = po["partner_id"][1]
        if po["state"] in ("purchase", "done", "cancel", "to approve"):
            results.append({"rfq": name, "vendor": vendor, "action": f"SKIPPED (already {po['state']})"})
            continue

        selected = keep.get(name, set())
        if not selected:
            odoo.call("purchase.order", "button_cancel", [po["id"]])
            _note(odoo, po["id"], "<p><b>RFQ cancelled</b> - supplier not selected in the "
                                  "approved comparison (VAAHINI bot).</p>")
            results.append({"rfq": name, "vendor": vendor, "action": "CANCELLED"})
            continue

        remove = [l for l in po["order_line"] if l not in selected]
        if remove:
            odoo.write("purchase.order", [po["id"]], {"order_line": [(2, l) for l in remove]})
        odoo.call("purchase.order", "button_confirm", [po["id"]])

        email = "-"
        if template:
            odoo.call("mail.template", "send_mail", [template], po["id"], force_send=True)
            email = "sent"

        done = odoo.read("purchase.order", [po["id"]], ["state", "amount_total", "picking_ids"])[0]
        receipts = [p["name"] for p in odoo.read("stock.picking", done["picking_ids"], ["name"])] \
            if done["picking_ids"] else []
        _note(odoo, po["id"], f"<p><b>Purchase Order confirmed</b> after Procurement Manager "
                              f"approval (VAAHINI bot). Lines removed: {len(remove)}. "
                              f"Receipt(s): {', '.join(receipts) or '-'}</p>")
        results.append({"rfq": name, "vendor": vendor,
                        "action": "CONFIRMED" if done["state"] == "purchase" else done["state"].upper(),
                        "lines_removed": len(remove), "amount_total": done["amount_total"],
                        "receipts": receipts, "email": email})
        close_approval_activities()
    return results
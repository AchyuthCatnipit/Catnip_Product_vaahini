"""Close old UC1 test POs that keep producing late reminders. Preview by default; add --apply to change Odoo."""
import sys

sys.path.insert(0, ".")
from shared.odoo_client import OdooClient  # noqa: E402

CANCEL = ["P00023", "P00046"]                                        # nothing received -> cancel PO
CLOSE = ["P00020", "P00026", "P00041", "P00049", "P00051", "P00074"]  # partly received -> cancel what is still due
APPLY = "--apply" in sys.argv

o = OdooClient()
pos = {p["name"]: p for p in o.search_read("purchase.order", [["name", "in", CANCEL + CLOSE]],
                                           ["name", "state", "receipt_status", "picking_ids", "origin"])}
print("MODE:", "APPLY - changing Odoo" if APPLY else "PREVIEW - nothing is changed (add --apply)")

for name in CANCEL + CLOSE:
    p = pos.get(name)
    if not p:
        print(f"{name}: not found - skipped")
        continue
    if not (p.get("origin") or "").startswith("UC1"):
        print(f"{name}: not a UC1 test PO ({p.get('origin')}) - skipped")
        continue
    if p["state"] != "purchase" or p["receipt_status"] == "full":
        print(f"{name}: already {p['state']} / {p['receipt_status']} - skipped")
        continue

    acts = o.search_read("mail.activity", [["res_model", "=", "purchase.order"], ["res_id", "=", p["id"]]], ["id", "summary"])
    if name in CANCEL:
        print(f"{name}: cancel PO (nothing received); close {len(acts)} task(s)")
    else:
        open_picks = o.search_read("stock.picking", [["id", "in", p["picking_ids"]], ["state", "not in", ["done", "cancel"]]], ["id", "name"])
        print(f"{name}: cancel remaining delivery {[k['name'] for k in open_picks]}; close {len(acts)} task(s)")

    if APPLY:
        if acts:
            o.call("mail.activity", "action_feedback", [a["id"] for a in acts], feedback="Test data cleanup")
        if name in CANCEL:
            o.call("purchase.order", "button_cancel", [p["id"]])
        elif open_picks:
            o.call("stock.picking", "action_cancel", [k["id"] for k in open_picks])

if APPLY:
    after = o.search_read("purchase.order", [["name", "in", CANCEL + CLOSE]], ["name", "state", "receipt_status"])
    print("\nAfter:")
    for p in sorted(after, key=lambda x: x["name"]):
        print(f"  {p['name']}: {p['state']} / {p['receipt_status']}")
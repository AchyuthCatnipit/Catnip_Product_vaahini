"""Use Case 1 - Step 9: follow up late deliveries (reminders + escalation)."""
import json
import urllib.request
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from shared.odoo_client import OdooClient

MARKER = "Delivery reminder sent"
ESCALATE_DAYS = 7
MAILPIT_API = "http://localhost:8025/api/v1/messages?limit=200"

_odoo = None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


def find_late_deliveries():
    """Open incoming receipts (from POs) whose scheduled date is before today."""
    odoo = _client()
    today_start = f"{date.today().isoformat()} 00:00:00"
    pickings = odoo.search_read("stock.picking",
                                [["picking_type_code", "=", "incoming"],
                                 ["state", "not in", ["done", "cancel", "draft"]],
                                 ["scheduled_date", "<", today_start],
                                 ["purchase_id", "!=", False]],
                                ["name", "purchase_id", "scheduled_date"], order="scheduled_date")
    late = []
    for p in pickings:
        po = odoo.read("purchase.order", [p["purchase_id"][0]],
                       ["name", "partner_id", "amount_total"])[0]
        email = odoo.read("res.partner", [po["partner_id"][0]], ["email"])[0]["email"] or ""
        expected = datetime.strptime(p["scheduled_date"], "%Y-%m-%d %H:%M:%S").date()
        days = (date.today() - expected).days
        lines = odoo.search_read("purchase.order.line", [["order_id", "=", po["id"]]],
                                 ["product_id", "product_qty", "qty_received"])
        pending = [f"{l['product_id'][1]}: {l['product_qty'] - l['qty_received']:g} pending"
                   for l in lines if l["qty_received"] < l["product_qty"]]
        late.append({"po": po["name"], "po_id": po["id"], "vendor": po["partner_id"][1],
                     "partner_id": po["partner_id"][0], "email": email, "receipt": p["name"],
                     "expected": expected.isoformat(), "days_late": days, "pending": pending,
                     "amount_total": po["amount_total"], "escalate": days >= ESCALATE_DAYS,
                     "reminder": "", "escalation": ""})
    return late


def send_delivery_reminders(late):
    """Email each vendor once per day; escalate long delays to the Procurement Manager once."""
    odoo = _client()
    today_start = f"{date.today().isoformat()} 00:00:00"
    admin = odoo.search_read("res.users", [["login", "=", "admin"]], ["id"], limit=1)

    for l in late:
        already = odoo.search_read("mail.message",
                                   [["model", "=", "purchase.order"], ["res_id", "=", l["po_id"]],
                                    ["body", "ilike", MARKER], ["date", ">=", today_start]],
                                   ["id"], limit=1)
        if already:
            l["reminder"] = "already sent today"
        elif not l["email"]:
            l["reminder"] = "SKIPPED - vendor has no email"
        else:
            items = "<br/>".join(l["pending"]) or "-"
            body = (f"<p>Dear {l['vendor']},</p>"
                    f"<p>This is a gentle reminder that our Purchase Order <b>{l['po']}</b> was "
                    f"expected on <b>{l['expected']}</b> and is now <b>{l['days_late']} day(s) "
                    f"overdue</b>.</p><p>Pending items:<br/>{items}</p>"
                    f"<p>Kindly share the dispatch status and the revised delivery date at the "
                    f"earliest.</p><p>Regards,<br/>Purchase Team, VAAHINI Pvt Ltd</p>")
            odoo.call("purchase.order", "message_post", [l["po_id"]], body=body,
                      subject=f"Reminder: PO {l['po']} overdue by {l['days_late']} day(s)",
                      partner_ids=[l["partner_id"]], message_type="comment",
                      subtype_xmlid="mail.mt_comment")
            odoo.call("purchase.order", "message_post", [l["po_id"]],
                      body=f"<p>{MARKER} to {l['email']} - {l['days_late']} day(s) late "
                           f"(VAAHINI bot)</p>",
                      message_type="comment", subtype_xmlid="mail.mt_note")
            l["reminder"] = "sent"

        if l["escalate"] and admin:
            try:
                open_act = odoo.search_read("mail.activity",
                                            [["res_model", "=", "purchase.order"],
                                             ["res_id", "=", l["po_id"]],
                                             ["summary", "ilike", "Escalation"]], ["id"], limit=1)
                if open_act:
                    l["escalation"] = "already escalated"
                else:
                    odoo.call("purchase.order", "activity_schedule", [l["po_id"]],
                              act_type_xmlid="mail.mail_activity_data_todo",
                              summary=f"Escalation: PO {l['po']} is {l['days_late']} days late",
                              note=f"{l['vendor']} has not delivered. Pending: {', '.join(l['pending'])}",
                              user_id=admin[0]["id"])
                    l["escalation"] = "escalated to Procurement Manager"
            except Exception as e:
                l["escalation"] = f"could not escalate: {e}"
    return late


def check_reminder_email_received(po_name, email):
    """Confirm in Mailpit that the reminder for this PO reached the vendor."""
    with urllib.request.urlopen(MAILPIT_API, timeout=10) as resp:
        messages = json.load(resp).get("messages", [])
    for m in messages:
        to = [t.get("Address", "").lower() for t in m.get("To", [])]
        if f"Reminder: PO {po_name}" in m.get("Subject", "") and email.lower() in to:
            return m["Subject"]
    raise AssertionError(f"No reminder email in Mailpit for {po_name} to {email}")


def write_late_report(late, path):
    cols = [("PO", 9), ("Vendor", 30), ("Receipt", 15), ("Expected", 11), ("Days late", 10),
            ("Pending items", 55), ("Total (Rs)", 12), ("Reminder", 20), ("Escalation", 32)]
    wb = Workbook()
    ws = wb.active
    ws.title = "Late Deliveries"
    ws.append([c[0] for c in cols])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    red, amber = PatternFill("solid", fgColor="FCE4D6"), PatternFill("solid", fgColor="FFF2CC")
    for l in late:
        ws.append([l["po"], l["vendor"], l["receipt"], l["expected"], l["days_late"],
                   "; ".join(l["pending"]), l["amount_total"], l["reminder"], l["escalation"]])
        for cell in ws[ws.max_row]:
            cell.fill = red if l["escalate"] else amber
    for i, c in enumerate(cols):
        ws.column_dimensions[chr(65 + i)].width = c[1]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)
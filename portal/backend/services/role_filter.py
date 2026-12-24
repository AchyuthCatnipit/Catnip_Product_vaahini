"""What each role sees on the Activity page: tasks by type, feed events by area. Super Admin and PM see everything."""
import re

ALL = {"super_admin", "procurement_manager"}

# ---------- tasks ----------
def task_type(t):
    text = f"{t.get('task', '')} {t.get('note', '')}"
    if re.search(r"Approve supplier selection", text, re.I):
        return "po_approval"
    if re.search(r"Confirm goods receipt|challan", text, re.I) or t.get("res_model") == "stock.picking":
        return "receipt"
    if re.search(r"replenishment|below minimum|low[- ]stock", text, re.I):
        return "low_stock"
    if re.search(r"Escalation", text, re.I):
        return "escalation"
    return "purchase"


TASKS_FOR = {
    "purchase_executive": {"escalation", "purchase"},
    "warehouse_supervisor": {"receipt", "low_stock"},
    "management": {"escalation", "po_approval"},
    "requester": set(),
}


def tasks(user, rows):
    if user.role in ALL:
        return rows
    allowed = TASKS_FOR.get(user.role, set())
    return [t for t in rows if task_type(t) in allowed]


# ---------- feed ----------
def event_area(f):
    text = re.sub(r"<[^>]+>", " ", f.get("text") or "")
    if re.search(r"comparison ready|selection APPROVED|selection REJECTED", text, re.I):
        return "approval"
    if re.search(r"Purchase Order confirmed", text, re.I):
        return "po_confirmed"
    if re.search(r"Escalation", text, re.I):
        return "escalation"
    if re.search(r"below minimum|replenishment|Low-stock", text, re.I):
        return "stock"
    if f.get("kind") == "Receipt" or re.search(r"received at gate|Goods received|backorder|challan", text, re.I):
        return "receipt"
    return "purchase"


FEED_FOR = {
    "purchase_executive": {"purchase", "approval", "po_confirmed", "escalation"},
    "warehouse_supervisor": {"receipt", "stock", "po_confirmed"},
    "management": {"approval", "po_confirmed", "escalation"},
    "requester": set(),
}


def feed(user, rows):
    if user.role in ALL:
        return rows
    allowed = FEED_FOR.get(user.role, set())
    return [f for f in rows if event_area(f) in allowed]
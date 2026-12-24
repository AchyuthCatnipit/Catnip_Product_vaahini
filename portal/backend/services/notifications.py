"""Admin notifications: every important bot action in the ERP becomes a message in the portal."""
import hashlib
import html
import re
import threading
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, func, select, update
from sqlalchemy.orm import Session

from ..db import Base, engine
from .odoo_data import activity_feed


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    key = Column(String(64), unique=True, index=True, nullable=False)
    at = Column(DateTime, nullable=False)  # UTC, as Odoo stores it
    kind = Column(String(40))
    level = Column(String(10))  # info / success / warning / error
    title = Column(String(200))
    message = Column(Text)
    documents = Column(String(300))
    read = Column(Boolean, default=False, nullable=False)


# first match wins: (pattern in the bot's note, kind, level, title)
RULES = [
    (r"AI could not read the quotation", "ai_quote_failed", "error", "AI could not read the quotation - please check"),
    (r"Escalation", "escalation", "error", "Late delivery escalated to manager"),
    (r"Delivery reminder sent", "reminder", "warning", "Reminder sent to vendor"),
    (r"RFQ emailed", "rfq_sent", "info", "RFQ emailed to vendor"),
    (r"Quotation email received", "quote", "info", "Quotation received from vendor"),
    (r"Quotation extracted by AI", "ai_quote", "info", "AI read the quotation"),
    (r"comparison ready", "approval", "warning", "Approval needed - supplier comparison ready"),
    (r"selection APPROVED", "approved", "success", "Supplier selection approved"),
    (r"selection REJECTED", "rejected", "error", "Supplier selection rejected"),
    (r"Purchase Order confirmed", "po", "success", "Purchase order confirmed and emailed"),
    (r"RFQ cancelled", "cancel", "info", "RFQ cancelled"),
    (r"received at gate", "challan", "warning", "Challan received - warehouse check needed"),
    (r"Goods received", "receipt", "success", "Goods received - stock updated"),
    (r"Low-stock order confirmed", "reorder", "success", "Low-stock order placed"),
    (r"instead - decided", "reorder_replaced", "info", "Draft RFQ replaced"),
    (r"below minimum", "low_stock", "error", "Low stock"),
]

_lock = threading.Lock()


def _plain(text):
    text = re.sub(r"<br\s*/?>|</p>", "\n", text or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return "\n".join(x.strip() for x in text.splitlines() if x.strip())

_ACTIVITY = re.compile(
    r"Dear\s+(?P<who>.+?)\s*,.*?Document:\s*\"?(?P<doc>[^\"]+?)\"?\s*\(.*?Summary:\s*(?P<summary>.+?)\s*Deadline:\s*(?P<due>\d{1,2}/\d{1,2}/\d{4})",
    re.S)


def _tidy(text):
    """Odoo's 'Dear X, VAAHINI has just assigned you the following activity...' -> one clear line."""
    m = _ACTIVITY.search(text or "")
    if not m:
        return text
    summary = re.sub(r"^\s*Escalation:\s*", "", m["summary"]).strip()
    try:
        due = datetime.strptime(m["due"], "%m/%d/%Y").strftime("%d %b %Y")
    except ValueError:
        due = m["due"]
    return f"{summary} - assigned to {m['who'].strip()} (due {due})"

def sync():
    """Turn new bot actions from the ERP into notifications. Runs every minute."""
    if not _lock.acquire(blocking=False):
        return 0
    try:
        groups = {}
        for f in activity_feed(limit=150):
            if not f.get("by_bot"):
                continue
            plain = _plain(f["text"])
            rule = next((r for r in RULES if re.search(r[0], plain, re.I)), None)
            if not rule:
                continue
            key = hashlib.sha1(f"{f['date']}|{plain}".encode("utf-8")).hexdigest()
            g = groups.setdefault(key, {"f": f, "plain": plain, "rule": rule, "docs": []})
            if f["document"] not in g["docs"]:
                g["docs"].append(f["document"])

        with Session(engine) as s:
            first_run = s.scalar(select(func.count(Notification.id))) == 0
            existing = set(s.scalars(select(Notification.key).where(Notification.key.in_(list(groups)))))
            added = 0
            for key, g in groups.items():
                if key in existing:
                    continue
                _, kind, level, title = g["rule"]
                if kind == "receipt" and re.search(r"return|Backorder: (?!-)", g["plain"], re.I):
                    level, title = "warning", "Goods received - with exceptions"
                s.add(Notification(key=key, at=datetime.strptime(g["f"]["date"], "%Y-%m-%d %H:%M:%S"),
                                   kind=kind, level=level, title=title, message=g["plain"][:500],
                                   documents=", ".join(g["docs"][:6]), read=first_run))
                added += 1
            s.commit()
            return added
    finally:
        _lock.release()


def latest(limit=60):
    with Session(engine) as s:
        rows = s.scalars(select(Notification).order_by(Notification.at.desc(), Notification.id.desc()).limit(limit)).all()
        unread = s.scalar(select(func.count(Notification.id)).where(Notification.read.is_(False)))
        return {"unread": unread, "items": [{
            "id": n.id, "at": n.at.isoformat() + "Z", "kind": n.kind, "level": n.level, "title": n.title,
            "message": _tidy(n.message), "documents": n.documents, "read": n.read} for n in rows]}


def mark_read(nid=None):
    with Session(engine) as s:
        q = update(Notification).values(read=True)
        if nid is not None:
            q = q.where(Notification.id == nid)
        s.execute(q)
        s.commit()

# ---------------------------------------------------------------- per-user, per-role view
from sqlalchemy import Column as _Col, Integer as _Int, UniqueConstraint as _UQ  # noqa: E402

from ..permissions import can  # noqa: E402


class NotificationRead(Base):
    """Who has read which notification (each user has their own unread count)."""
    __tablename__ = "notification_reads"
    id = _Col(_Int, primary_key=True)
    user_id = _Col(_Int, index=True, nullable=False)
    notification_id = _Col(_Int, index=True, nullable=False)
    __table_args__ = (_UQ("user_id", "notification_id"),)


KIND_PERM = {
    "rfq_sent": "notify.purchase", "quote": "notify.purchase", "ai_quote": "notify.purchase",
    "ai_quote_failed": "notify.purchase", "cancel": "notify.purchase", "reminder": "notify.purchase",
    "escalation": "notify.purchase", "task_done": "notify.purchase",
    "approval": "notify.approval", "approved": "notify.approval", "rejected": "notify.approval",
    "po": "notify.po",
    "challan": "notify.warehouse", "receipt": "notify.warehouse",
    "low_stock": "notify.stock", "reorder": "notify.stock", "reorder_replaced": "notify.stock",
}
KIND_BY_TITLE = {r[3]: r[1] for r in RULES}
_reads_ready = False


def _session():
    from ..db import SessionLocal, engine
    global _reads_ready
    if not _reads_ready:
        NotificationRead.__table__.create(bind=engine, checkfirst=True)
        _reads_ready = True
    return SessionLocal()


def _display(item):
    """Correct the title of older notifications and flag failed AI readings."""
    msg = item.get("message") or ""
    kind = item.get("kind") or KIND_BY_TITLE.get(item.get("title"), "")
    if re.search(r"To-Do done", msg, re.I):
        item.update(title="Task completed", level="success")
        kind = "task_done"
    elif kind == "ai_quote" and re.search(r"Rs None|None days", msg):
        item.update(title="AI could not read the quotation - please check", level="error")
        kind = "ai_quote_failed"
    item["kind"] = kind
    return item


def _visible(user, limit=400):
    items = [_display(dict(x)) for x in latest(limit=limit)["items"]]
    return [x for x in items if can(user, KIND_PERM.get(x["kind"], "admin"))]


def for_user(user, limit=60):
    items = _visible(user)
    with _session() as db:
        read = {r[0] for r in db.query(NotificationRead.notification_id).filter(NotificationRead.user_id == user.id)}
    for x in items:
        x["read"] = x["id"] in read
    return {"unread": sum(1 for x in items if not x["read"]), "items": items[:limit]}


def mark_read_for(user, nid):
    with _session() as db:
        if not db.query(NotificationRead).filter_by(user_id=user.id, notification_id=nid).first():
            db.add(NotificationRead(user_id=user.id, notification_id=nid))
            db.commit()


def mark_all_for(user):
    ids = [x["id"] for x in _visible(user)]
    with _session() as db:
        done = {r[0] for r in db.query(NotificationRead.notification_id).filter(NotificationRead.user_id == user.id)}
        db.add_all([NotificationRead(user_id=user.id, notification_id=i) for i in ids if i not in done])
        db.commit()
"""Super Admin: one audit trail - portal security events + business decisions."""
import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import ROOT
from ..db import get_db
from ..models import AuditLog
from ..security import require_role
from fastapi import Depends
from ..permissions import allow
router = APIRouter(prefix="/api/audit", tags=["audit"], dependencies=[Depends(allow("admin"))])
admin_only = require_role("super_admin")
ACTIONS_FILE = ROOT / "logs" / "portal_actions.jsonl"

CATEGORY = {"auth": "Login", "login": "Login", "user": "Users", "profile": "Password",
            "uc1": "UC1 Approval", "uc2": "UC2 Warehouse", "lowstock": "Low-stock Order", "task": "Task"}


def _business_events():
    if not ACTIONS_FILE.exists():
        return []
    out = []
    for line in ACTIONS_FILE.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        flow = e.get("flow", "action")
        action = f"{flow}.{e.get('decision') or 'done'}"
        skip = {"at", "user", "flow", "decision"}
        detail = "; ".join(f"{k}: {v}" for k, v in e.items() if k not in skip and v not in ("", [], None))
        out.append({"at": e.get("at"), "user": e.get("user", ""), "action": action, "detail": detail, "ip": "",
                    "ok": e.get("ok", True) is not False})
    return out


@router.get("")
def audit_trail(search: str = "", category: str = "", limit: int = 500, admin=Depends(admin_only),
                db: Session = Depends(get_db)):
    rows = [{"at": a.at.isoformat(timespec="seconds"), "user": a.user_email, "action": a.action, "detail": a.detail or "",
             "ip": a.ip or "", "ok": "fail" not in a.action}
            for a in db.scalars(select(AuditLog).order_by(AuditLog.at.desc()).limit(3000))]
    rows += _business_events()
    for r in rows:
        r["category"] = CATEGORY.get(r["action"].split(".")[0], r["action"].split(".")[0].title())
    q = search.strip().lower()
    if q:
        rows = [r for r in rows if q in f"{r['user']} {r['action']} {r['detail']} {r['ip']}".lower()]
    if category:
        rows = [r for r in rows if r["category"] == category]
    rows.sort(key=lambda r: r["at"] or "", reverse=True)
    return {"categories": sorted(set(CATEGORY.values())), "rows": rows[:limit]}
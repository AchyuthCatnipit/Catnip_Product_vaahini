"""Super Admin: manage portal users (create, edit, enable/disable, reset password)."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ROLES, User
from ..security import audit, hash_password, require_role

router = APIRouter(prefix="/api/users", tags=["users"])
admin_only = require_role("super_admin")

ROLE_LABELS = {
    "super_admin": "Super Admin",
    "procurement_manager": "Procurement Manager",
    "purchase_executive": "Purchase Executive",
    "warehouse_supervisor": "Warehouse Supervisor (Gate & Stores)",
    "requester": "Requester",
    "management": "Management / Finance",
}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreate(BaseModel):
    email: str
    full_name: str
    role: str = "super_admin"
    password: str


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: str | None = None
    is_active: bool | None = None


class PasswordReset(BaseModel):
    password: str


def password_problems(p: str):
    rules = [(len(p) >= 10, "at least 10 characters"), (re.search(r"[A-Z]", p), "an uppercase letter"),
             (re.search(r"[a-z]", p), "a lowercase letter"), (re.search(r"\d", p), "a number"),
             (re.search(r"[^A-Za-z0-9]", p), "a symbol")]
    return [msg for ok, msg in rules if not ok]


def _check_password(p: str):
    missing = password_problems(p)
    if missing:
        raise HTTPException(400, "Password needs " + ", ".join(missing))


def _out(u: User):
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
            "role_label": ROLE_LABELS.get(u.role, u.role), "is_active": u.is_active,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "last_login": u.last_login.isoformat() if u.last_login else None}


def _ip(request: Request):
    return request.client.host if request.client else ""


def _other_active_admins(db: Session, uid: int):
    return db.scalar(select(func.count(User.id)).where(User.role == "super_admin", User.is_active.is_(True),
                                                       User.id != uid))


@router.get("/roles")
def roles(admin: User = Depends(admin_only)):
    return [{"value": r, "label": ROLE_LABELS.get(r, r)} for r in ROLES]


@router.get("")
def list_users(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [_out(u) for u in db.scalars(select(User).order_by(User.created_at)).all()]


@router.post("")
def create_user(body: UserCreate, request: Request, admin: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    name = body.full_name.strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(400, "Enter a valid email address")
    if not name:
        raise HTTPException(400, "Enter the full name")
    if body.role not in ROLES:
        raise HTTPException(400, "Unknown role")
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "A user with this email already exists")
    _check_password(body.password)
    u = User(email=email, full_name=name, role=body.role, password_hash=hash_password(body.password), is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    audit(db, admin.email, "user.create", f"{email} ({ROLE_LABELS.get(body.role, body.role)})", _ip(request))
    return _out(u)


@router.patch("/{uid}")
def update_user(uid: int, body: UserUpdate, request: Request, admin: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    changes = []
    if body.full_name is not None and body.full_name.strip() and body.full_name.strip() != u.full_name:
        changes.append(f"name '{u.full_name}' -> '{body.full_name.strip()}'")
        u.full_name = body.full_name.strip()
    if body.role is not None and body.role != u.role:
        if body.role not in ROLES:
            raise HTTPException(400, "Unknown role")
        if u.role == "super_admin" and not _other_active_admins(db, u.id):
            raise HTTPException(400, "This is the last active Super Admin - add another one first")
        changes.append(f"role {u.role} -> {body.role}")
        u.role = body.role
    if body.is_active is not None and body.is_active != u.is_active:
        if not body.is_active:
            if u.id == admin.id:
                raise HTTPException(400, "You cannot disable your own account")
            if u.role == "super_admin" and not _other_active_admins(db, u.id):
                raise HTTPException(400, "This is the last active Super Admin - it cannot be disabled")
        changes.append("enabled" if body.is_active else "disabled")
        u.is_active = body.is_active
    if not changes:
        return _out(u)
    db.commit()
    audit(db, admin.email, "user.update", f"{u.email}: " + "; ".join(changes), _ip(request))
    return _out(u)


@router.post("/{uid}/password")
def reset_password(uid: int, body: PasswordReset, request: Request, admin: User = Depends(admin_only),
                   db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    _check_password(body.password)
    u.password_hash = hash_password(body.password)
    db.commit()
    audit(db, admin.email, "user.password_reset", u.email, _ip(request))
    return {"ok": True}
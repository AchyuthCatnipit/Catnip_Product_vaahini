"""Login and current-user endpoints, with account lockout and per-IP rate limiting."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import LoginAttempt, User
from ..security import audit, create_token, get_current_user, require_role, verify_password
from ..permissions import permissions_for

router = APIRouter(prefix="/api/auth", tags=["auth"])

WINDOW = timedelta(minutes=15)   # failures are counted over this window
MAX_FAILS = 5                    # wrong passwords before the account locks
LOCK_FOR = timedelta(minutes=15) # how long the account stays locked
IP_MAX = 20                      # failed / blocked attempts per IP per window


class LoginIn(BaseModel):
    email: str
    password: str


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
            "permissions": permissions_for(u.role),
            "last_login": u.last_login.isoformat() if u.last_login else None}


def _record(db, email, ip, kind):
    db.add(LoginAttempt(email=email, ip=ip, at=datetime.utcnow(), kind=kind))
    db.commit()


def _recent_fails(db, email, now):
    """Failures since the last successful login / unlock, inside the window."""
    reset = (db.query(LoginAttempt.at)
             .filter(LoginAttempt.email == email, LoginAttempt.kind.in_(["ok", "unlock"]))
             .order_by(LoginAttempt.at.desc()).first())
    since = max(now - WINDOW, reset[0]) if reset else now - WINDOW
    return (db.query(LoginAttempt)
            .filter(LoginAttempt.email == email, LoginAttempt.kind == "fail", LoginAttempt.at > since)
            .order_by(LoginAttempt.at).all())


def lock_minutes_left(db, email, now=None):
    now = now or datetime.utcnow()
    fails = _recent_fails(db, email, now)
    if len(fails) < MAX_FAILS:
        return 0
    until = fails[-1].at + LOCK_FOR
    return max(0, int((until - now).total_seconds() // 60) + 1) if until > now else 0


def _ip_blocked(db, ip, now):
    if not ip:
        return False
    n = (db.query(LoginAttempt)
         .filter(LoginAttempt.ip == ip, LoginAttempt.kind.in_(["fail", "blocked"]), LoginAttempt.at > now - WINDOW)
         .count())
    return n >= IP_MAX


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    ip = request.client.host if request.client else ""
    now = datetime.utcnow()

    if _ip_blocked(db, ip, now):
        _record(db, email, ip, "blocked")
        audit(db, email, "login_blocked_ip", "too many attempts from this IP", ip=ip)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Too many login attempts from this network - try again in 15 minutes")

    left = lock_minutes_left(db, email, now)
    if left:
        _record(db, email, ip, "blocked")
        audit(db, email, "login_while_locked", ip=ip)
        raise HTTPException(status.HTTP_423_LOCKED,
                            f"Account locked after too many wrong passwords - try again in {left} min")

    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        _record(db, email, ip, "fail")
        audit(db, email, "login_failed", ip=ip)
        fails = len(_recent_fails(db, email, now))
        if fails >= MAX_FAILS:
            audit(db, email, "account_locked", f"{MAX_FAILS} wrong passwords", ip=ip)
            raise HTTPException(status.HTTP_423_LOCKED,
                                f"Account locked after {MAX_FAILS} wrong passwords - try again in {int(LOCK_FOR.total_seconds() // 60)} min")
        remaining = MAX_FAILS - fails
        hint = f" ({remaining} attempt{'s' if remaining > 1 else ''} left before the account is locked)" if remaining <= 2 else ""
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password" + hint)

    _record(db, email, ip, "ok")
    db.query(LoginAttempt).filter(LoginAttempt.at < now - timedelta(days=30)).delete()  # keep the table small
    user.last_login = datetime.now()
    db.commit()
    audit(db, user.email, "login", ip=ip)
    return {"access_token": create_token(user), "token_type": "bearer", "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


# ---------------- Super Admin: see and clear lockouts ----------------
@router.get("/locks")
def locks(db: Session = Depends(get_db), admin=Depends(require_role("super_admin"))):
    now = datetime.utcnow()
    out = {}
    for (email,) in db.query(User.email).all():
        left = lock_minutes_left(db, email, now)
        if left:
            out[email] = left
    return out


@router.post("/unlock/{user_id}")
def unlock(user_id: int, request: Request, db: Session = Depends(get_db), admin=Depends(require_role("super_admin"))):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    _record(db, user.email, request.client.host if request.client else "", "unlock")
    audit(db, admin.email, "account_unlocked", user.email, ip=request.client.host if request.client else "")
    return {"ok": True}
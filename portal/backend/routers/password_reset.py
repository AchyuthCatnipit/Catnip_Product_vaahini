"""Forgot password: email a one-time reset link (valid 15 minutes), then set a new password."""
import hashlib
import logging
import os
import secrets
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage

from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..config import ROOT
from ..db import get_db
from ..models import PasswordReset, User
from ..security import audit, hash_password
from .users import password_problems

load_dotenv(ROOT / ".env")
log = logging.getLogger("password_reset")
router = APIRouter(prefix="/api/password-reset", tags=["password-reset"])

SMTP_HOST = os.getenv("PORTAL_SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("PORTAL_SMTP_PORT", "1025"))   # Mailpit for now; real mail server later
PORTAL_URL = os.getenv("PORTAL_URL", "http://localhost:5173")
VALID_MINUTES = 15
MAX_PER_15_MIN = 3
GENERIC = ("If this email belongs to an active account, a reset link has been sent. "
           "It is valid for 15 minutes.")


class ResetRequest(BaseModel):
    email: str


class ResetConfirm(BaseModel):
    token: str
    new_password: str


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:2]}{'*' * max(len(name) - 2, 1)}@{domain}"


def _send(to: str, name: str, link: str):
    msg = EmailMessage()
    msg["Subject"] = "VAAHINI ERP - reset your password"
    msg["From"] = "VAAHINI ERP <no-reply@vaahini.local>"
    msg["To"] = to
    msg.set_content(
        f"Hello {name},\n\n"
        f"We received a request to reset your VAAHINI ERP password.\n"
        f"Open this link within {VALID_MINUTES} minutes to choose a new password:\n\n{link}\n\n"
        f"If you did not ask for this, ignore this email - your password stays the same.\n\nVAAHINI ERP")
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.send_message(msg)
    except Exception as e:
        log.error("Could not send reset email to %s: %s", to, e)


def _valid_reset(db: Session, token: str):
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == _hash(token or "")))
    if not row or row.used_at or row.expires_at < datetime.now():
        return None, None
    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        return None, None
    return row, user


@router.post("/request")
def request_reset(body: ResetRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else ""
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email, User.is_active.is_(True)))
    if not user:
        audit(db, email or "-", "auth.reset_requested", "unknown or disabled email", ip)
        return {"message": GENERIC}
    recent = db.scalar(select(func.count(PasswordReset.id)).where(
        PasswordReset.user_id == user.id, PasswordReset.created_at > datetime.now() - timedelta(minutes=15)))
    if recent >= MAX_PER_15_MIN:
        audit(db, user.email, "auth.reset_requested", "blocked - too many requests", ip)
        return {"message": GENERIC}
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))
               .values(used_at=datetime.now()))          # older links stop working
    token = secrets.token_urlsafe(32)
    db.add(PasswordReset(user_id=user.id, token_hash=_hash(token),
                         expires_at=datetime.now() + timedelta(minutes=VALID_MINUTES)))
    db.commit()
    tasks.add_task(_send, user.email, user.full_name, f"{PORTAL_URL}/reset-password?token={token}")
    audit(db, user.email, "auth.reset_requested", "reset link emailed", ip)
    return {"message": GENERIC}


@router.get("/verify")
def verify(token: str, db: Session = Depends(get_db)):
    row, user = _valid_reset(db, token)
    return {"valid": bool(row), "email": _mask(user.email) if user else None}


@router.post("/confirm")
def confirm(body: ResetConfirm, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else ""
    row, user = _valid_reset(db, body.token)
    if not row:
        raise HTTPException(400, "This reset link is invalid or has expired - please request a new one")
    missing = password_problems(body.new_password)
    if missing:
        raise HTTPException(400, "Password needs " + ", ".join(missing))
    user.password_hash = hash_password(body.new_password)
    row.used_at = datetime.now()
    db.commit()
    audit(db, user.email, "auth.password_reset_done", "via email link", ip)
    return {"ok": True}

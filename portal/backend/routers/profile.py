"""My Profile: account details, photo, email change and own password."""
import io
import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import audit, get_current_user, hash_password, verify_password
from .users import EMAIL_RE, ROLE_LABELS, password_problems

router = APIRouter(prefix="/api/profile", tags=["profile"])

AVATAR_DIR = Path(__file__).resolve().parent.parent / "uploads" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)
MAX_BYTES = 2 * 1024 * 1024
PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{6,18}$")
AVATAR_NAME_RE = re.compile(r"^[a-f0-9]{32}\.png$")


class ProfileUpdate(BaseModel):
    full_name: str
    phone: str = ""


class EmailChange(BaseModel):
    new_email: str
    current_password: str


class ChangePassword(BaseModel):
    current_password: str
    new_password: str


def _ip(request: Request):
    return request.client.host if request.client else ""


def _out(u: User):
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "phone": u.phone or "",
            "role": u.role, "role_label": ROLE_LABELS.get(u.role, u.role),
            "avatar_url": f"/api/profile/avatar/{u.avatar}.png" if u.avatar else None,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "last_login": u.last_login.isoformat() if u.last_login else None}


@router.get("")
def my_profile(user: User = Depends(get_current_user)):
    return _out(user)


@router.put("")
def update_profile(body: ProfileUpdate, request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    name, phone = body.full_name.strip(), body.phone.strip()
    if not name:
        raise HTTPException(400, "Name cannot be empty")
    if phone and not PHONE_RE.match(phone):
        raise HTTPException(400, "Enter a valid phone number, e.g. +91 98765 43210")
    changes = []
    if name != user.full_name:
        changes.append(f"name -> '{name}'")
        user.full_name = name
    if phone != (user.phone or ""):
        changes.append("phone updated")
        user.phone = phone
    if changes:
        db.commit()
        audit(db, user.email, "profile.update", "; ".join(changes), _ip(request))
    return _out(user)


@router.post("/email")
def change_email(body: EmailChange, request: Request, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    new = body.new_email.strip().lower()
    if not verify_password(body.current_password, user.password_hash):
        audit(db, user.email, "profile.email_failed", "wrong current password", _ip(request))
        raise HTTPException(400, "Current password is wrong")
    if not EMAIL_RE.match(new):
        raise HTTPException(400, "Enter a valid email address")
    if new == user.email:
        raise HTTPException(400, "This is already your email")
    if db.scalar(select(User).where(func.lower(User.email) == new)):
        raise HTTPException(409, "Another user already has this email")
    old = user.email
    user.email = new
    db.commit()
    audit(db, new, "profile.email_changed", f"{old} -> {new}", _ip(request))
    return _out(user)


@router.post("/avatar")
async def upload_avatar(request: Request, file: UploadFile = File(...), user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "Photo is larger than 2 MB")
    try:
        Image.open(io.BytesIO(data)).verify()
        img = Image.open(io.BytesIO(data))
    except Exception:
        raise HTTPException(400, "This file is not a valid image")
    if img.format not in ("JPEG", "PNG", "WEBP"):
        raise HTTPException(400, "Use a JPG, PNG or WEBP photo")
    img = img.convert("RGB")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((256, 256))
    token = secrets.token_hex(16)
    img.save(AVATAR_DIR / f"{token}.png", "PNG")   # re-saved: strips location/camera data from the photo
    old = user.avatar
    user.avatar = token
    db.commit()
    if old:
        (AVATAR_DIR / f"{old}.png").unlink(missing_ok=True)
    audit(db, user.email, "profile.photo_changed", "", _ip(request))
    return _out(user)


@router.delete("/avatar")
def remove_avatar(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.avatar:
        (AVATAR_DIR / f"{user.avatar}.png").unlink(missing_ok=True)
        user.avatar = ""
        db.commit()
        audit(db, user.email, "profile.photo_removed", "", _ip(request))
    return _out(user)


@router.get("/avatar/{name}")
def get_avatar(name: str):
    path = AVATAR_DIR / name
    if not AVATAR_NAME_RE.match(name) or not path.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/password")
def change_password(body: ChangePassword, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        audit(db, user.email, "profile.password_failed", "wrong current password", _ip(request))
        raise HTTPException(400, "Current password is wrong")
    if body.new_password == body.current_password:
        raise HTTPException(400, "New password must be different from the current one")
    missing = password_problems(body.new_password)
    if missing:
        raise HTTPException(400, "Password needs " + ", ".join(missing))
    user.password_hash = hash_password(body.new_password)
    db.commit()
    audit(db, user.email, "profile.password_changed", "", _ip(request))
    return {"ok": True}
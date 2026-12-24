"""Small key/value settings changed by the Super Admin (e.g. the PO approval limit)."""
from sqlalchemy import Column, String, Text

from ..db import Base, SessionLocal, engine


class AppSetting(Base):
    __tablename__ = "app_settings"
    key = Column(String(64), primary_key=True)
    value = Column(Text)


DEFAULTS = {"po_approval_limit": "100000"}
_ready = False


def _db():
    global _ready
    if not _ready:
        AppSetting.__table__.create(bind=engine, checkfirst=True)
        _ready = True
    return SessionLocal()


def get(key):
    with _db() as db:
        row = db.get(AppSetting, key)
        return row.value if row else DEFAULTS.get(key)


def set_value(key, value):
    with _db() as db:
        row = db.get(AppSetting, key)
        if row:
            row.value = str(value)
        else:
            db.add(AppSetting(key=key, value=str(value)))
        db.commit()


def po_limit() -> float:
    try:
        return float(get("po_approval_limit"))
    except (TypeError, ValueError):
        return float(DEFAULTS["po_approval_limit"])
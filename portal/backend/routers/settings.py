from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..permissions import allow
from ..security import audit, get_current_user
from ..services import settings_store as store

router = APIRouter(prefix="/api/settings", tags=["settings"])


class Limits(BaseModel):
    po_approval_limit: float


@router.get("")
def read_settings(user=Depends(get_current_user)):
    return {"po_approval_limit": store.po_limit()}


@router.put("")
def write_settings(body: Limits, request: Request, user=Depends(allow("admin")), db: Session = Depends(get_db)):
    if body.po_approval_limit < 0:
        raise HTTPException(400, "The limit cannot be negative")
    old = store.po_limit()
    store.set_value("po_approval_limit", body.po_approval_limit)
    audit(db, user.email, "settings.po_approval_limit", f"Rs {old:,.0f} -> Rs {body.po_approval_limit:,.0f}",
          request.client.host if request.client else "")
    return {"po_approval_limit": store.po_limit()}
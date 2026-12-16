from fastapi import APIRouter, Depends

from ..security import get_current_user
from ..services import notifications as svc

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(user=Depends(get_current_user)):
    return svc.latest()


@router.post("/read-all")
def read_all(user=Depends(get_current_user)):
    svc.mark_read()
    return {"ok": True}


@router.post("/{nid}/read")
def read_one(nid: int, user=Depends(get_current_user)):
    svc.mark_read(nid)
    return {"ok": True}


@router.post("/sync")
def sync_now(user=Depends(get_current_user)):
    return {"added": svc.sync()}
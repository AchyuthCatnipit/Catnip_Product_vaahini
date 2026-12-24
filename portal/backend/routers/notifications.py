from fastapi import APIRouter, Depends

from ..security import get_current_user
from ..services import notifications as svc

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(user=Depends(get_current_user)):
    """Only the notifications this user's role should see, with their own read status."""
    return svc.for_user(user)


@router.post("/read-all")
def read_all(user=Depends(get_current_user)):
    svc.mark_all_for(user)
    return {"ok": True}


@router.post("/{nid}/read")
def read_one(nid: int, user=Depends(get_current_user)):
    svc.mark_read_for(user, nid)
    return {"ok": True}
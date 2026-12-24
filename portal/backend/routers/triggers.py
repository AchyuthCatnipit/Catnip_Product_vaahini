from fastapi import APIRouter, Depends, HTTPException

from ..security import get_current_user
from ..services import scheduler as svc

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/triggers", tags=["triggers"], dependencies=[Depends(allow("admin"))])


def _check(tid):
    if tid not in svc.TRIGGERS:
        raise HTTPException(404, "Unknown trigger")


@router.get("")
def list_triggers(user=Depends(get_current_user)):
    return svc.list_triggers()


@router.get("/history")
def run_history(user=Depends(get_current_user)):
    return svc.history()


@router.post("/{tid}/run")
def run_now(tid: str, user=Depends(get_current_user)):
    _check(tid)
    svc.run_now(tid)
    return {"ok": True}


@router.post("/{tid}/pause")
def pause(tid: str, user=Depends(get_current_user)):
    _check(tid)
    svc.set_paused(tid, True)
    return {"ok": True}


@router.post("/{tid}/resume")
def resume(tid: str, user=Depends(get_current_user)):
    _check(tid)
    svc.set_paused(tid, False)
    return {"ok": True}
import subprocess

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..security import get_current_user
from ..services import approvals as svc

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


class Decision(BaseModel):
    comment: str = ""


@router.get("")
def list_approvals(refresh: bool = False, user=Depends(get_current_user)):
    return svc.pending_list(force=refresh)


@router.post("/{key}/{decision}")
def decide(key: str, decision: str, body: Decision, user=Depends(get_current_user)):
    if key not in svc.FLOWS or decision not in ("approve", "reject"):
        raise HTTPException(404, "Unknown approval")
    if decision == "reject" and not body.comment.strip():
        raise HTTPException(400, "Please give a reason for rejecting")
    try:
        return svc.act(key, decision, user, body.comment.strip())
    except ValueError as e:
        raise HTTPException(409, str(e))
    except RuntimeError as e:
        raise HTTPException(423, str(e))
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The workflow took too long - check Activity in a minute")
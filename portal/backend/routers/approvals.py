import subprocess

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..permissions import allow, can
from ..security import get_current_user
from ..services import approvals as svc

router = APIRouter(prefix="/api/approvals", tags=["approvals"], dependencies=[Depends(allow("approvals.view"))])


class Decision(BaseModel):
    comment: str = ""
    rejects: list[str] = []
    adjustments: list[str] = []


class TaskDone(BaseModel):
    feedback: str = ""


@router.get("")
def list_approvals(refresh: bool = False, user=Depends(get_current_user)):
    return svc.pending_list(force=refresh)


@router.post("/tasks/{task_id}/done")
def task_done(task_id: int, body: TaskDone, user=Depends(get_current_user)):
    if not can(user, "tasks.done"):
        raise HTTPException(403, "Your role cannot complete tasks")
    try:
        svc.complete_task(task_id, user, body.feedback.strip())
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.post("/{key}/{decision}")
def decide(key: str, decision: str, body: Decision, user=Depends(get_current_user)):
    if key not in svc.FLOWS or decision not in ("approve", "reject"):
        raise HTTPException(404, "Unknown approval")
    if not can(user, f"approve.{key}"):
        raise HTTPException(403, "Your role cannot approve this")
    if decision == "reject" and not body.comment.strip():
        raise HTTPException(400, "Please give a reason for rejecting")
    try:
        # svc.act() checks the step (PM / Management) and saves the approval-history snapshot
        result = svc.act(key, decision, user, body.comment.strip(), body.rejects, body.adjustments)
        if key == "uc2" and decision == "approve" and result["ok"]:
            from ..services import scheduler
            scheduler.run_now("stock_check")
        return result
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    except RuntimeError as e:
        raise HTTPException(423, str(e))
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The workflow took too long - check Activity in a minute")
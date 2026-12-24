from fastapi import APIRouter, Depends

from ..security import get_current_user
from ..services import history

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/approval-history", tags=["approval-history"], dependencies=[Depends(allow("approvals.history"))])


@router.get("")
def approval_history(user=Depends(get_current_user)):
    return history.history()
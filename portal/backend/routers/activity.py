from fastapi import APIRouter, Depends

from ..permissions import allow
from ..security import get_current_user
from ..services import local_data, odoo_data, role_filter

router = APIRouter(prefix="/api/activity", tags=["activity"], dependencies=[Depends(allow("activity.view"))])


@router.get("/feed")
def feed(limit: int = 100, user=Depends(get_current_user)):
    """What the bot and Odoo did on POs and receipts, newest first - only the events this role works with."""
    rows = odoo_data.activity_feed(max(limit * 3, 300))  # fetch more, then keep this role's events
    return role_filter.feed(user, rows)[: limit * 3]


@router.get("/tasks")
def tasks(user=Depends(get_current_user)):
    """Tasks waiting for a person - only the task types this role handles."""
    return role_filter.tasks(user, odoo_data.open_tasks())


@router.get("/bot-runs", dependencies=[Depends(allow("admin"))])
def runs():
    return local_data.bot_runs()


@router.get("/ai-usage", dependencies=[Depends(allow("admin"))])
def ai():
    return local_data.ai_usage()
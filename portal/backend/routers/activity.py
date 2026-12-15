from fastapi import APIRouter, Depends

from ..security import require_role
from ..services import local_data, odoo_data

router = APIRouter(prefix="/api/activity", tags=["activity"],
                   dependencies=[Depends(require_role("super_admin"))])


@router.get("/feed")
def feed(limit: int = 100):
    """Everything the bot and Odoo did on purchase orders and receipts, newest first."""
    return odoo_data.activity_feed(limit)


@router.get("/tasks")
def tasks():
    """Approvals, escalations and reviews waiting for a person."""
    return odoo_data.open_tasks()


@router.get("/bot-runs")
def runs():
    return local_data.bot_runs()


@router.get("/ai-usage")
def ai():
    return local_data.ai_usage()
from fastapi import APIRouter, Depends

from ..security import require_role
from ..services import local_data, odoo_data

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"],
                   dependencies=[Depends(require_role("super_admin"))])


@router.get("")
def dashboard(days: int = 30):
    data = odoo_data.dashboard_summary(days)
    data["ai"] = local_data.ai_usage()
    data["bots"] = local_data.bot_runs(limit=20)
    data["challans"] = local_data.challans()["by_status"]
    return data
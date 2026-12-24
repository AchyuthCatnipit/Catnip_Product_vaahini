from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from ..security import require_role
from ..services import local_data, odoo_data
from ..permissions import allow
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(allow("dashboard.view"))])


@router.get("")
def dashboard(days: int = 30, date_from: str | None = None, date_to: str | None = None):
    data = odoo_data.dashboard_summary(days)
    data["ai"] = local_data.ai_usage()
    data["bots"] = local_data.bot_runs(limit=20)
    challans = local_data.challans()
    data["challans"] = challans["by_status"]
    data["period"] = None

    if date_from and date_to:
        try:
            f, t = date.fromisoformat(date_from), date.fromisoformat(date_to)
        except ValueError:
            raise HTTPException(400, "Dates must be YYYY-MM-DD")
        if t < f:
            raise HTTPException(400, "'To' date is before 'From' date")
        if (t - f).days > 366:
            raise HTTPException(400, "Choose a period of one year or less")
        p = odoo_data.dashboard_period(date_from, date_to)
        data["purchase"].update(p["purchase"])
        data["inventory"].update(p["inventory"])
        data["trend"] = p["trend"]
        in_period = [d for d in challans["documents"] if date_from <= (d.get("received") or "")[:10] <= date_to]
        data["challans"] = dict(Counter(d["status"] for d in in_period))
        data["period"] = {"from": date_from, "to": date_to}
    return data
"""Who can do what. One place to change a role's rights. Super Admin can always do everything."""
from fastapi import Depends, HTTPException, status

from .models import User
from .security import get_current_user

PM, PE, WH, RQ, MG = "procurement_manager", "purchase_executive", "warehouse_supervisor", "requester", "management"

PERMS = {
    "dashboard.view": {PM, PE, WH, MG},
    "purchase.view": {PM, PE, WH, MG},
    "requests.create": {PM, PE, RQ},
    "inventory.view": {PM, PE, WH, MG},
    "challan.upload": {PM, WH},
    "approve.uc1": {PM, MG},
    "approve.uc2": {PM, WH},
    "approve.lowstock": {PM},
    "tasks.done": {PM, PE, WH},
    "activity.view": {PM, PE, WH, MG},
    "reports.view": {PM, MG},
    "approvals.history": {PM, MG},
    "approvals.view": {PM, PE, WH, MG},
    "notify.purchase": {PM, PE},          # RFQs, quotes, reminders, escalations, tasks
    "notify.approval": {PM, MG},          # supplier comparison ready / approved / rejected
    "notify.po": {PM, PE, MG, WH},        # PO confirmed (warehouse: goods are coming)
    "notify.warehouse": {PM, WH},         # challans, goods received, backorders
    "notify.stock": {PM, WH},             # low stock, reorders   # see the approval centre / tasks
    "admin": set(),                      # triggers, users, audit: Super Admin only
}


def can(user: User, perm: str) -> bool:
    return user.role == "super_admin" or user.role in PERMS.get(perm, set())


def permissions_for(role: str) -> list[str]:
    return sorted(PERMS) if role == "super_admin" else sorted(p for p, roles in PERMS.items() if role in roles)


def allow(perm: str):
    """FastAPI dependency: the logged-in user must have this permission."""
    def checker(user: User = Depends(get_current_user)) -> User:
        if not can(user, perm):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not have access to this")
        return user
    return checker
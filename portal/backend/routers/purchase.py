from fastapi import APIRouter, Depends, HTTPException

from portal.backend.permissions import allow

from ..security import require_role
from ..services import odoo_data
from ..services import match as po_match
from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/purchase", tags=["purchase"],
                   dependencies=[Depends(allow("purchase.view"))])


@router.get("/orders")
def orders(state: str | None = None, search: str | None = None):
    """state: rfq | po | cancel (empty = all)"""
    return odoo_data.list_orders(state, search)


@router.get("/orders/{po_id}")
def order(po_id: int):
    data = odoo_data.order_detail(po_id)
    if not data:
        raise HTTPException(404, "Purchase order not found")
    return data


@router.get("/vendors")
def vendors():
    return odoo_data.vendors()



@router.get("/match")
def match():
    return po_match.match()
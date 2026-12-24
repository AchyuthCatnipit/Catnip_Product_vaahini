from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..security import get_current_user
from ..services import lowstock as svc

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/lowstock", tags=["lowstock"], dependencies=[Depends(allow("approve.lowstock"))])


class Order(BaseModel):
    product_id: int
    vendor_id: int
    qty: float


@router.get("/alerts")
def list_alerts(refresh: bool = False, user=Depends(get_current_user)):
    return svc.alerts(force=refresh)


@router.post("/confirm")
def confirm_order(body: Order, user=Depends(get_current_user)):
    try:
        return svc.confirm(body.product_id, body.vendor_id, body.qty, user)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(423, str(e))
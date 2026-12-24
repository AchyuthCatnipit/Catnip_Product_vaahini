from fastapi import APIRouter, Depends, HTTPException

from ..security import require_role
from ..services import local_data, odoo_data

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/inventory", tags=["inventory"],
                   dependencies=[Depends(allow("inventory.view"))])


@router.get("/stock")
def stock():
    return odoo_data.stock_levels()


@router.get("/receipts")
def receipts(state: str | None = None):
    """state: open | done | late (empty = all)"""
    return odoo_data.receipts(state)


@router.get("/receipts/{picking_id}")
def receipt(picking_id: int):
    data = odoo_data.receipt_detail(picking_id)
    if not data:
        raise HTTPException(404, "Receipt not found")
    return data


@router.get("/challans")
def challans():
    return local_data.challans()

import re
from urllib.parse import quote
from fastapi import HTTPException
from fastapi.responses import Response
from ..security import get_current_user
from ..services.odoo_data import attachment_file


@router.get("/attachments/{att_id}")
def download_attachment(att_id: int, user=Depends(get_current_user)):
    found = attachment_file(att_id)
    if not found:
        raise HTTPException(status_code=404, detail="Document not found")
    name, mimetype, content = found
    clean = re.sub(r"^[A-Za-z0-9]{8}_", "", name)   # drop the random prefix the bot adds
    return Response(content=content, media_type=mimetype,
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(clean)}"})
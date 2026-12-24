"""Purchase requests from the portal: form or Excel -> the file UC1 reads -> start the UC1 trigger."""
import io
import json
import re
import sys
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import ROOT
from ..db import get_db
from ..security import audit, get_current_user
from ..services import scheduler
from ..services.odoo_data import odoo

from fastapi import Depends
from ..permissions import allow
from ..permissions import can


PO_DIR = str(ROOT / "vaahini-po")
if PO_DIR not in sys.path:
    sys.path.insert(0, PO_DIR)
import po_library  # noqa: E402  (the same validation the UC1 bot uses)

router = APIRouter(prefix="/api/requests", tags=["requests"], dependencies=[Depends(allow("requests.create"))])
HEADERS = ["Request ID", "Department", "Requested By", "Product Code", "Product Name", "Quantity",
           "Preferred Supplier", "Required By", "Remarks"]
REQUESTS_FILE = ROOT / "vaahini-po" / "input" / "purchase_requests.xlsx"
HISTORY = ROOT / "logs" / "purchase_requests.jsonl"
MAX_ROWS = 200
MAX_BYTES = 2 * 1024 * 1024


class Row(BaseModel):
    request_id: str = ""
    department: str = ""
    requested_by: str = ""
    product_code: str = ""
    product_name: str = ""
    quantity: float | None = None
    preferred_supplier: str = ""
    required_by: str = ""
    remarks: str = ""


class Rows(BaseModel):
    rows: list[Row]


def _text(v):
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.isoformat()[:10]
    return str(v).strip()


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _as_request(r: Row):
    return {"Request ID": r.request_id, "Department": r.department, "Requested By": r.requested_by,
            "Product Code": r.product_code, "Product Name": r.product_name, "Quantity": r.quantity,
            "Preferred Supplier": r.preferred_supplier or None, "Required By": r.required_by or None,
            "Remarks": r.remarks or None}


NO_PROBLEM = {"", "-", "none", "ok", "valid", "nan"}


def _issues(res):
    """The bot returns problems as a list or as text ('-' when none) - handle both."""
    if not isinstance(res, dict):
        return []
    raw = res.get("issues", res.get("Issues", res.get("problems", [])))
    if raw is None:
        raw = []
    if isinstance(raw, str):
        raw = re.split(r"[;|\n]", raw)
    return [str(x).strip() for x in raw if str(x).strip().lower() not in NO_PROBLEM]


def _check(rows):
    results = po_library.validate_requests([_as_request(r) for r in rows])
    codes = [r.product_code for r in rows if r.product_code]
    names = {p["default_code"]: p["name"] for p in odoo().search_read(
        "product.product", [["default_code", "in", codes]], ["default_code", "name"])} if codes else {}
    out = []
    for r, res in zip(rows, results):
        issues = _issues(res)
        row = r.model_dump()
        row["product_name"] = names.get(r.product_code, r.product_name)
        out.append({**row, "ok": not issues, "issues": issues})
    return out


@router.get("/options")
def options(user=Depends(get_current_user)):
    o = odoo()
    products = o.search_read("product.product", [["purchase_ok", "=", True], ["default_code", "!=", False]],
                             ["default_code", "name", "product_tmpl_id", "qty_available"], order="default_code")
    infos = o.search_read("product.supplierinfo", [], ["product_tmpl_id", "partner_id"])
    by_tmpl = {}
    for i in infos:
        by_tmpl.setdefault(i["product_tmpl_id"][0], set()).add(i["partner_id"][1])
    return {"products": [{"code": p["default_code"], "name": p["name"], "on_hand": p["qty_available"],
                          "vendors": sorted(by_tmpl.get(p["product_tmpl_id"][0], []))} for p in products]}


@router.post("/validate")
def validate(body: Rows, user=Depends(get_current_user)):
    if len(body.rows) > MAX_ROWS:
        raise HTTPException(400, f"Maximum {MAX_ROWS} rows at a time")
    return _check(body.rows)


@router.post("/upload")
async def upload(file: UploadFile = File(...), user=Depends(get_current_user)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "File is larger than 2 MB")
    try:
        ws = load_workbook(io.BytesIO(data), data_only=True).active
    except Exception:
        raise HTTPException(400, "This is not a valid .xlsx file - use the template")
    headers = [_text(c.value) for c in ws[1]]
    missing = [h for h in ("Product Code", "Quantity", "Required By") if h not in headers]
    if missing:
        raise HTTPException(400, "Missing column(s): " + ", ".join(missing) + " - use the template")
    rows = []
    for values in ws.iter_rows(min_row=2, values_only=True):
        if all(v in (None, "") for v in values):
            continue
        d = dict(zip(headers, values))
        rows.append(Row(request_id=_text(d.get("Request ID")), department=_text(d.get("Department")),
                        requested_by=_text(d.get("Requested By")), product_code=_text(d.get("Product Code")),
                        product_name=_text(d.get("Product Name")), quantity=_num(d.get("Quantity")),
                        preferred_supplier=_text(d.get("Preferred Supplier")), required_by=_text(d.get("Required By")),
                        remarks=_text(d.get("Remarks"))))
    if not rows:
        raise HTTPException(400, "The file has no request rows")
    if len(rows) > MAX_ROWS:
        raise HTTPException(400, f"Maximum {MAX_ROWS} rows at a time")
    return _check(rows)


@router.post("/submit")
def submit(body: Rows, request: Request, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not body.rows:
        raise HTTPException(400, "Add at least one request")
    if len(body.rows) > MAX_ROWS:
        raise HTTPException(400, f"Maximum {MAX_ROWS} rows at a time")
    batch = datetime.now().strftime("PR-%Y%m%d-%H%M%S")
    names = {p["default_code"]: p["name"] for p in odoo().search_read(
        "product.product", [["default_code", "in", [r.product_code for r in body.rows]]], ["default_code", "name"])}
    for i, r in enumerate(body.rows, 1):
        r.request_id = f"{batch}-{i:02d}"
        r.requested_by = r.requested_by or user.full_name
        r.product_name = names.get(r.product_code, r.product_name)
    checked = _check(body.rows)
    valid = [c for c in checked if c["ok"]]
    if not valid:
        raise HTTPException(400, "None of the rows are valid - fix the problems shown and try again")

    wb = Workbook()
    ws = wb.active
    ws.title = "Requests"
    ws.append(HEADERS)
    for c in valid:
        ws.append([c["request_id"], c["department"] or None, c["requested_by"], c["product_code"], c["product_name"],
                   c["quantity"], c["preferred_supplier"] or None, c["required_by"], c["remarks"] or None])
    REQUESTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb.save(REQUESTS_FILE)

    HISTORY.parent.mkdir(exist_ok=True)
    with HISTORY.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"batch": batch, "at": datetime.now().isoformat(timespec="seconds"), "user": user.email,
                             "by": user.full_name, "submitted": len(valid), "skipped": len(checked) - len(valid),
                             "items": [f"{c['product_code']} x {c['quantity']:g}" for c in valid]}) + "\n")
    audit(db, user.email, "requests.submitted", f"{batch}: {len(valid)} request(s)",
          request.client.host if request.client else "")
    scheduler.run_now("uc1_requests")
    return {"batch": batch, "submitted": len(valid), "skipped": len(checked) - len(valid), "rows": checked}


STEPS = ["Submitted", "RFQs sent", "Quotes in", "PO confirmed", "Delivered"]


def _progress(rfqs):
    """Where a request is now: step = index of the last completed step in STEPS."""
    if not rfqs:
        return {"step": 0, "label": "Submitted - the bot is creating RFQs", "tone": "info"}
    confirmed = [r for r in rfqs if r["state"] in ("purchase", "done")]
    if confirmed:
        receipts = {r["receipt"] for r in confirmed}
        if receipts == {"full"}:
            return {"step": 4, "label": "Delivered", "tone": "success"}
        if receipts & {"partial", "full"}:
            return {"step": 3, "label": "Partly delivered - rest is on backorder", "tone": "warning"}
        return {"step": 3, "label": "PO confirmed - waiting for delivery", "tone": "success"}
    if all(r["state"] == "cancel" for r in rfqs):
        return {"step": 2, "label": "Not ordered (rejected or cancelled)", "tone": "error"}
    live = [r for r in rfqs if r["state"] != "cancel"]
    quoted = sum(1 for r in live if r["quoted"])
    if quoted:
        if quoted == len(live):
            return {"step": 2, "label": f"Quotes in ({quoted}/{len(live)}) - waiting for approval", "tone": "info"}
        return {"step": 1, "label": f"Quotes coming in ({quoted}/{len(live)})", "tone": "info"}
    return {"step": 1, "label": "RFQs sent to vendors - waiting for quotes", "tone": "info"}


@router.get("/history")
def history(mine: bool = False, user=Depends(get_current_user)):
    if not HISTORY.exists():
        return []
    items = [json.loads(x) for x in HISTORY.read_text(encoding="utf-8").splitlines() if x.strip()]
    # A Requester only ever sees their own requests; others can choose "Mine only"
    if mine or not can(user, "purchase.view"):
        items = [h for h in items if h.get("user") == user.email]
    items = items[-50:]
    items.reverse()
    o = odoo()
    for h in items:
        pos = o.search_read("purchase.order", [["origin", "ilike", h["batch"]]],
                            ["name", "partner_id", "state", "receipt_status"], order="id")
        ids = [p["id"] for p in pos]
        quoted = {m["res_id"] for m in o.search_read(
            "mail.message", [["model", "=", "purchase.order"], ["res_id", "in", ids],
                             ["body", "ilike", "Quotation extracted by AI"]], ["res_id"])} if ids else set()
        h["rfqs"] = [{"id": p["id"], "name": p["name"], "vendor": p["partner_id"][1], "state": p["state"],
                      "receipt": p.get("receipt_status") or "", "quoted": p["id"] in quoted} for p in pos]
        h["progress"] = _progress(h["rfqs"])
        h["steps"] = STEPS
    return items

@router.get("/template")
def template(user=Depends(get_current_user)):
    wb = Workbook()
    ws = wb.active
    ws.title = "Requests"
    ws.append(HEADERS)
    ws.append(["(filled automatically)", "Packing", "Your name", "P002", "Corrugated Carton Box 18x12x12", 500,
               "Mysore Packaging Co", date.today().isoformat(), "Example row - replace or delete"])
    for col, width in zip("ABCDEFGHI", (22, 14, 18, 14, 34, 10, 26, 14, 30)):
        ws.column_dimensions[col].width = width
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": 'attachment; filename="VAAHINI-purchase-request-template.xlsx"'})
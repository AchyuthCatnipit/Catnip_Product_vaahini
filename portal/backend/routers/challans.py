"""Upload delivery challans (PDF / photo) from the portal -> UC2 drop folder -> start the UC2 trigger."""
import hashlib
import io
import json
import re
import secrets
import sys
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from ..config import ROOT
from ..db import get_db
from ..security import audit, get_current_user
from ..services import approvals, scheduler

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/challans", tags=["challans"], dependencies=[Depends(allow("challan.upload"))])
DROP = ROOT / "vaahini-grn" / "input" / "drop"
LOG = ROOT / "logs" / "challan_uploads.jsonl"
MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 5
STATUS = {"collected": "Waiting for AI", "extracted": "Read by AI", "validated": "Checked - waiting for warehouse",
          "ready": "Checked - waiting for warehouse", "pending": "Waiting for warehouse", "received": "Received in stock",
          "done": "Received in stock", "rejected": "Rejected", "duplicate": "Duplicate"}


def _kind(data: bytes):
    if data.startswith(b"%PDF-"):
        return ".pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    return None


def _registry():
    grn = str(ROOT / "vaahini-grn")
    if grn not in sys.path:
        sys.path.insert(0, grn)
    import grn_library as gl
    try:
        return gl._load_registry()
    except Exception:
        return []


def _clean_name(name):
    return re.sub(r"[^\w.\- ()]", "_", name or "file")[:80]


@router.post("/upload")
async def upload(request: Request, files: list[UploadFile] = File(...), note: str = Form(""),
                 user=Depends(get_current_user), db: Session = Depends(get_db)):
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Maximum {MAX_FILES} files at a time")
    known = {e.get("sha256") for e in _registry()}
    if LOG.exists():
        known |= {json.loads(x).get("sha256") for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()}
    DROP.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(exist_ok=True)
    saved, rejected = [], []
    for f in files:
        original = _clean_name(f.filename)
        data = await f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            rejected.append({"name": original, "reason": "Larger than 10 MB"})
            continue
        ext = _kind(data)
        if not ext:
            rejected.append({"name": original, "reason": "Not a PDF, JPG or PNG (iPhone HEIC photos: set Camera > Formats > Most Compatible)"})
            continue
        if ext != ".pdf":
            try:
                Image.open(io.BytesIO(data)).verify()
            except Exception:
                rejected.append({"name": original, "reason": "The image is damaged or not a real image"})
                continue
        sha = hashlib.sha256(data).hexdigest()
        if sha in known:
            rejected.append({"name": original, "reason": "This exact file was already uploaded"})
            continue
        known.add(sha)
        stored = f"portal_{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(3)}{ext}"
        (DROP / stored).write_bytes(data)
        entry = {"at": datetime.now().isoformat(timespec="seconds"), "user": user.email, "by": user.full_name,
                 "original": original, "file": stored, "sha256": sha, "size": len(data), "note": note.strip()[:200]}
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        audit(db, user.email, "challan.uploaded", f"{original} -> {stored}", request.client.host if request.client else "")
        saved.append({"name": original, "file": stored})

    waiting = approvals.is_pending("uc2")
    if saved and not waiting:
        scheduler.run_now("uc2_challans")
    return {"saved": saved, "rejected": rejected, "queued": bool(saved and waiting)}


@router.get("/uploads")
def uploads(user=Depends(get_current_user)):
    if not LOG.exists():
        return []
    items = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()][-20:]
    items.reverse()
    by_sha = {e.get("sha256"): e for e in _registry()}
    for i in items:
        e = by_sha.get(i["sha256"])
        raw = (e or {}).get("status", "")
        i["status"] = STATUS.get(raw, raw.replace("_", " ").capitalize() if raw else "Waiting to be collected")
        i.pop("sha256", None)
    return items
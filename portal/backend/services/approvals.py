"""Runs the existing LangGraph approval workflows (UC1, UC2) for the portal."""
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime

from ..config import ROOT

FLOWS = {
    "uc1": {
        "script": ROOT / "vaahini-po" / "uc1_approval_flow.py",
        "title": "Approve supplier selection (UC1)",
        "what": "The AI compared all vendor quotations. Approve = confirm the selected POs, email them to the "
                "vendors and cancel the other RFQs. Reject = nothing is ordered.",
    },
    "uc2": {
        "script": ROOT / "vaahini-grn" / "uc2_receipt_flow.py",
        "title": "Confirm goods receipt (UC2)",
        "what": "Delivery challans were checked against the POs. Approve = update stock in the ERP, create "
                "backorders for short deliveries and record returns. Reject = nothing is received.",
    },
}

ACTION_LOG = ROOT / "logs" / "portal_actions.jsonl"
_lock = threading.Lock()
_cache = {"at": 0.0, "data": None}
CACHE_SECONDS = 15


def _run(script, *args, timeout=900):
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([sys.executable, str(script), *args], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    out = p.stdout.strip()
    if p.returncode != 0 and p.stderr:
        out += "\n" + p.stderr.strip()[-2000:]
    return p.returncode, out


def _field(text, name):
    for line in text.splitlines():
        if line.startswith(name):
            return line.split(":", 1)[1].strip()
    return ""


def _status(key):
    f = FLOWS[key]
    code, out = _run(f["script"], "status", timeout=120)
    next_step = _field(out, "Next step")
    return {
        "key": key, "title": f["title"], "what": f["what"],
        "workflow": _field(out, "Workflow"), "status": _field(out, "Status"), "next_step": next_step,
        "pending": code == 0 and "wait" in next_step.lower(),
        "details": out,
    }


def pending_list(force=False):
    if not force and _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    data = [_status(k) for k in FLOWS]
    _cache.update(at=time.time(), data=data)
    return data


def act(key, decision, user, comment):
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Another approval is being processed - try again in a moment")
    try:
        current = _status(key)
        if not current["pending"]:
            raise ValueError("Nothing is waiting for approval in this workflow")
        by = f"{user.full_name} ({user.email}) via VAAHINI portal"
        code, out = _run(FLOWS[key]["script"], decision, "--by", by, "--comment", comment or "")
        ACTION_LOG.parent.mkdir(exist_ok=True)
        with ACTION_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "at": datetime.now().isoformat(timespec="seconds"), "user": user.email, "flow": key,
                "workflow": current["workflow"], "decision": decision, "comment": comment, "ok": code == 0,
            }) + "\n")
        _cache["data"] = None
        return {"ok": code == 0, "output": out}
    finally:
        _lock.release()
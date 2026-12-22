"""Runs the existing LangGraph approval workflows (UC1, UC2) for the portal."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime

from ..config import ROOT
from .odoo_data import odoo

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
        "what": "Delivery challans were checked against the POs. Check the physical count, change the accepted "
                "quantity if needed, then Approve = update stock, create backorders and record returns.",
    },
}

GRN = ROOT / "vaahini-grn"
ADJUST_RE = re.compile(r"^.+:[A-Za-z0-9_\-]+=\d+(\.\d+)?$")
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


def _uc2_proposals(thread_id):
    """Read the paused UC2 workflow state (the receipt proposals) from its LangGraph checkpoint."""
    if str(GRN) not in sys.path:
        sys.path.insert(0, str(GRN))
        import uc2_receipt_flow as flow  # type: ignore  (added to sys.path at runtime)
    from langgraph.checkpoint.sqlite import SqliteSaver
    conn = sqlite3.connect(str(flow.OUT / "uc2_workflow.db"), check_same_thread=False)
    try:
        app = flow.build_app(SqliteSaver(conn))
        snap = app.get_state({"configurable": {"thread_id": thread_id}})
        return snap.values.get("proposals", [])
    finally:
        conn.close()


def _status(key):
    f = FLOWS[key]
    code, out = _run(f["script"], "status", timeout=120)
    next_step = _field(out, "Next step")
    item = {
        "key": key, "title": f["title"], "what": f["what"],
        "workflow": _field(out, "Workflow"), "status": _field(out, "Status"), "next_step": next_step,
        "pending": code == 0 and "wait" in next_step.lower(),
        "details": out,
    }
    if key == "uc2" and item["pending"]:
        try:
            item["proposals"] = _uc2_proposals(item["workflow"])
        except Exception as e:
            item["proposals_error"] = str(e)
    return item


def pending_list(force=False):
    if not force and _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    data = [_status(k) for k in FLOWS]
    _cache.update(at=time.time(), data=data)
    return data


def act(key, decision, user, comment, rejects=(), adjustments=()):
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Another approval is being processed - try again in a moment")
    try:
        current = _status(key)
        if not current["pending"]:
            raise ValueError("Nothing is waiting for approval in this workflow")
        by = f"{user.full_name} ({user.email}) via VAAHINI portal"
        args = [decision, "--by", by, "--comment", comment or ""]

        if key == "uc2" and decision == "approve":
            props = current.get("proposals") or []
            challans = {p["challan_no"] for p in props}
            lines = {(p["challan_no"], l["code"].upper()) for p in props for l in p["lines"]}
            for r in rejects:
                if r not in challans:
                    raise ValueError(f"Unknown challan {r}")
            for a in adjustments:
                if not ADJUST_RE.match(a):
                    raise ValueError(f"Bad quantity change '{a}'")
                challan, code = a.split("=")[0].rsplit(":", 1)
                if (challan, code.upper()) not in lines:
                    raise ValueError(f"Unknown product {code} on challan {challan}")
            if rejects:
                args += ["--reject", *rejects]
            if adjustments:
                args += ["--adjust", *adjustments]

        code, out = _run(FLOWS[key]["script"], *args)
        ACTION_LOG.parent.mkdir(exist_ok=True)
        with ACTION_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "at": datetime.now().isoformat(timespec="seconds"), "user": user.email, "flow": key,
                "workflow": current["workflow"], "decision": decision, "comment": comment,
                "rejects": list(rejects), "adjustments": list(adjustments), "ok": code == 0,
            }) + "\n")
        _cache["data"] = None
        return {"ok": code == 0, "output": out}
    finally:
        _lock.release()


def complete_task(task_id, user, feedback):
    """Mark an Odoo To-Do (activity) on a PO or receipt as done, with the portal user's comment."""
    o = odoo()
    rows = o.search_read("mail.activity",
                         [["id", "=", task_id], ["res_model", "in", ["purchase.order", "stock.picking"]]],
                         ["id", "summary"], limit=1)
    if not rows:
        raise ValueError("Task not found - it may already be done")
    o.call("mail.activity", "action_feedback", [task_id],
           feedback=f"{feedback or 'Done'} - by {user.full_name} via VAAHINI portal")
    with ACTION_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "user": user.email,
                             "flow": "task", "task": rows[0]["summary"], "feedback": feedback}) + "\n")

def is_pending(key):
    return any(x["key"] == key and x["pending"] for x in pending_list(force=True))


def invalidate():
    _cache["data"] = None
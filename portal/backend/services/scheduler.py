"""VAAHINI triggers: runs the existing bots on a schedule - the same steps as demo/run_demo.py."""
import json
import os
import sys
import threading
import shutil
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from ..config import ROOT
from . import approvals, lowstock, notifications
from .odoo_data import odoo
from .backup import backup_portal_db

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from shared.bot_runner import run_and_record  # noqa: E402

PY = sys.executable
TZ = "Asia/Kolkata"
QUOTE_WAIT_HOURS = 48
REQUESTS_FILE = ROOT / "vaahini-po" / "input" / "purchase_requests.xlsx"
RUN_LOG = ROOT / "logs" / "trigger_runs.jsonl"
STATE_FILE = ROOT / "logs" / "trigger_state.json"


def robot(name, path):
    return [PY, "-m", "robot", "--pythonpath", ".", "--outputdir", f"logs/robot/{name}", path]


class Skip(Exception):
    """Nothing to do this time - not an error."""


def _step(title, cmd):
    code = run_and_record(title, cmd)
    if code != 0:
        raise RuntimeError(f"'{title}' failed (exit {code}) - see logs/robot or the uvicorn window")


def _load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


STATE = _load_state()


def _save_state():
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(STATE, indent=2), encoding="utf-8")


def _uc1_sent_rfqs():
    return odoo().search_read("purchase.order", [["origin", "=like", "UC1 %"], ["state", "=", "sent"]],
                              ["id", "name", "create_date","origin"])


def _with_note(ids, text):
    if not ids:
        return set()
    rows = odoo().search_read("mail.message", [["model", "=", "purchase.order"], ["res_id", "in", ids],
                                               ["body", "ilike", text]], ["res_id"])
    return {r["res_id"] for r in rows}


# ------------------------------------------------------------------ jobs
def _archive_requests():
    """Keep a copy of every processed request file as a record."""
    folder = REQUESTS_FILE.parent / "processed"
    folder.mkdir(exist_ok=True)
    shutil.copy2(REQUESTS_FILE, folder / f"requests_{datetime.now():%Y%m%d_%H%M%S}.xlsx")


def job_uc1_requests():
    # An earlier run created the RFQs but emailing failed: retry ONLY the email step
    if STATE.get("uc1_send_pending"):
        _step("UC1 step 5: email RFQs to vendors (retry)", robot("uc1_send", "vaahini-po/uc1_send_rfqs.robot"))
        STATE.pop("uc1_send_pending", None)
        _save_state()
        return "RFQs emailed to vendors (retry after an earlier failure)"

    if not REQUESTS_FILE.exists():
        raise Skip("No new purchase requests")
    mtime = REQUESTS_FILE.stat().st_mtime
    if mtime <= STATE.get("requests_mtime", 0):
        raise Skip("No new purchase requests")

    _step("UC1 steps 1-4: validate requests, create draft RFQs", robot("uc1_rfqs", "vaahini-po/uc1_create_rfqs.robot"))
    # Mark the file processed straight away, so a later failure can never create the RFQs twice
    STATE["requests_mtime"] = mtime
    STATE["uc1_send_pending"] = True
    STATE.pop("uc1_compared", None)
    _save_state()
    _archive_requests()

    _step("UC1 step 5: email RFQs to vendors", robot("uc1_send", "vaahini-po/uc1_send_rfqs.robot"))
    STATE.pop("uc1_send_pending", None)
    _save_state()
    return "New purchase requests processed - RFQs emailed to vendors"


def job_uc1_quotes():
    if approvals.is_pending("uc1"):
        raise Skip("Supplier approval already waiting in the portal")
    sent = _uc1_sent_rfqs()
    if not sent:
        raise Skip("No RFQs waiting for vendor quotations")
    ids = [r["id"] for r in sent]

    received = _with_note(ids, "Quotation email received")
    if len(received) < len(ids):
        run_and_record("UC1 step 6: read replies, match to RFQs", robot("uc1_read", "vaahini-po/uc1_read_quotes.robot"))
        received = _with_note(ids, "Quotation email received")
    extracted = _with_note(ids, "Quotation extracted by AI")
    if received - extracted:
        _step("UC1 step 6: AI extracts quotations", robot("uc1_extract", "vaahini-po/uc1_extract_quotes.robot"))
        extracted = _with_note(ids, "Quotation extracted by AI")
    failed = _with_note(ids, "AI could not read the quotation") - extracted

    # Each purchase request batch is compared on its own, so an old unanswered RFQ never blocks a new request
    batches = {}
    for r in sent:
        batches.setdefault(r["origin"], []).append(r)
    compared = STATE.get("uc1_compared")
    if not isinstance(compared, dict):
        compared = {}
    now = datetime.utcnow()
    waiting = []
    for origin in sorted(batches, key=lambda o: min(r["create_date"] for r in batches[o])):
        rfqs = batches[origin]
        b_ids = {r["id"] for r in rfqs}
        got, bad = b_ids & extracted, b_ids & failed
        oldest = min(datetime.strptime(r["create_date"], "%Y-%m-%d %H:%M:%S") for r in rfqs)
        overdue = now - oldest > timedelta(hours=QUOTE_WAIT_HOURS)
        label = origin.replace("UC1 ", "")
        if not got:
            extra = f", {len(bad)} could not be read - check the RFQ notes" if bad else ""
            waiting.append(f"{label}: {len(b_ids & received)}/{len(b_ids)} replies, 0 read by AI{extra}")
            continue
        if len(got | bad) < len(b_ids) and not overdue:
            left = max(1, QUOTE_WAIT_HOURS - int((now - oldest).total_seconds() // 3600))
            waiting.append(f"{label}: {len(got)}/{len(b_ids)} quotes in, comparing in {left} h if the rest don't reply")
            continue
        if compared.get(origin) == sorted(got):
            continue
        _step(f"UC1 step 7: CrewAI comparison for {label} -> wait for approval",
              [PY, "vaahini-po/uc1_approval_flow.py", "start", "--origin", origin])
        compared[origin] = sorted(got)
        STATE["uc1_compared"] = compared
        _save_state()
        approvals.invalidate()
        return f"{label}: {len(got)}/{len(b_ids)} quotations compared by AI - approval sent to the portal"
    if waiting:
        raise Skip("Waiting for vendor quotations - " + "; ".join(waiting))
    raise Skip("These quotations were already compared - waiting for new ones")

def job_uc2_challans():
    if approvals.is_pending("uc2"):
        raise Skip("Warehouse confirmation already waiting in the portal")
    grn = str(ROOT / "vaahini-grn")
    if grn not in sys.path:
        sys.path.insert(0, grn)
    import grn_library as gl
    import uc2_receipt_flow as flow

    run_and_record("UC2 steps 1-2: pending POs, collect challans", robot("uc2_collect", "vaahini-grn/uc2_collect_challans.robot"))
    has = lambda status: any(e["status"] == status for e in gl._load_registry())  # noqa: E731
    if has("collected"):
        _step("UC2 step 3: AI reads challans", robot("uc2_extract", "vaahini-grn/uc2_extract_challans.robot"))
    if has("extracted"):
        _step("UC2 steps 4-5: validate, flag exceptions", robot("uc2_validate", "vaahini-grn/uc2_validate_challans.robot"))
    ready = [e for e in gl._load_registry() if e["status"] in flow.rg.READY]
    if not ready:
        raise Skip("No new delivery challans")
    _step("UC2 step 6: prepare receipts -> wait for warehouse", [PY, "vaahini-grn/uc2_receipt_flow.py", "start"])
    approvals.invalidate()
    return f"{len(ready)} challan(s) checked by AI - warehouse confirmation sent to the portal"


def _utc_now():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def job_late_followup():
    since = _utc_now()
    _step("UC1 step 9: late delivery reminders", robot("uc1_followup", "vaahini-po/uc1_delivery_followup.robot"))
    o = odoo()
    reminders = o.call("mail.message", "search_count",
                       [["model", "=", "purchase.order"], ["body", "ilike", "Delivery reminder sent"],
                        ["create_date", ">=", since]])
    escalations = o.call("mail.activity", "search_count",
                         [["summary", "ilike", "Escalation"], ["create_date", ">=", since]])
    late = o.call("stock.picking", "search_count",
                  [["picking_type_code", "=", "incoming"], ["state", "not in", ["done", "cancel"]],
                   ["scheduled_date", "<", since]])
    if not reminders and not escalations:
        raise Skip(f"No new reminders due - {late} late delivery(s), vendors already reminded today")
    return f"{reminders} reminder(s) emailed to vendors, {escalations} escalation(s) to the manager ({late} late deliveries)"


def job_stock_check():
    since = _utc_now()
    _step("UC2 steps 8-9: stock check, replenishment RFQs", robot("uc2_reorder", "vaahini-grn/uc2_reorder.robot"))
    lowstock._cache["data"] = None
    new_rfqs = odoo().search_read("purchase.order", [["origin", "=like", "UC2 REORDER%"], ["create_date", ">=", since]],
                                  ["name"])
    low = [p for p in lowstock.reorder.check_stock_levels() if p["on_hand"] + p["incoming"] < p["min"]]
    if not low:
        raise Skip("All products are above minimum stock")
    codes = ", ".join(p["code"] for p in low)
    if new_rfqs:
        return f"Low stock: {codes} - draft RFQ {', '.join(r['name'] for r in new_rfqs)} prepared, choose the vendor in the bell"
    if lowstock.alerts(force=True):
        return f"Low stock: {codes} - waiting for you to choose a vendor in the bell"
    raise Skip(f"Low stock: {codes} - already on order, nothing new to do")


TRIGGERS = {
    "uc1_requests": {"name": "UC1 · New purchase requests", "use_case": "UC1", "schedule": "Every 5 minutes",
                     "what": "When purchase_requests.xlsx is new or changed: validate, create draft RFQs, email vendors.",
                     "trigger": IntervalTrigger(minutes=5), "fn": job_uc1_requests},
    "uc1_quotes": {"name": "UC1 · Vendor quotations inbox", "use_case": "UC1", "schedule": "Every 5 minutes",
                   "what": "Read quotation replies, AI extracts prices; when all are in, AI comparison -> approval pop-up.",
                   "trigger": IntervalTrigger(minutes=5), "fn": job_uc1_quotes},
    "uc2_challans": {"name": "UC2 · Delivery challans inbox", "use_case": "UC2", "schedule": "Every 5 minutes",
                     "what": "Collect challans, AI reads and validates them -> warehouse confirmation pop-up.",
                     "trigger": IntervalTrigger(minutes=5), "fn": job_uc2_challans},
    "late_followup": {"name": "UC1 · Late delivery reminders", "use_case": "UC1", "schedule": "Daily 10:00",
                      "what": "Email vendors about overdue POs; escalate to the manager after 7 days.",
                      "trigger": CronTrigger(hour=10, minute=0, timezone=TZ), "fn": job_late_followup},
    "stock_check": {"name": "UC2 · Stock check & reorder", "use_case": "UC2",
                    "schedule": "Daily 18:00 + after every goods receipt",
                    "what": "Compare stock with minimum levels, draft replenishment RFQs -> low-stock pop-up.",
                    "trigger": CronTrigger(hour=18, minute=0, timezone=TZ), "fn": job_stock_check},
    "portal_backup": {"name": "System · Portal backup", "use_case": "System", "schedule": "Daily 01:30",
                      "what": "Safe copy of the portal database (users, roles, settings, notifications, audit log). Keeps the last 14.",
                      "trigger": CronTrigger(hour=1, minute=30), "fn": backup_portal_db},
}

_running = {tid: threading.Lock() for tid in TRIGGERS}
scheduler = BackgroundScheduler(timezone=TZ)


def _execute(tid):
    lock = _running[tid]
    if not lock.acquire(blocking=False):
        return
    started = datetime.now()
    STATE.setdefault("runs", {})[tid] = {"started": started.isoformat(timespec="seconds"), "result": "running", "message": ""}
    try:
        result, message = "ok", TRIGGERS[tid]["fn"]() or "Done"
    except Skip as s:
        result, message = "skipped", str(s)
    except Exception as e:
        result, message = "failed", str(e)
    finally:
        lock.release()
    try:  # turn whatever the bot just did into notifications right away
        notifications.sync()
    except Exception:
        pass
    run = {"trigger": tid, "started": started.isoformat(timespec="seconds"),
           "seconds": round((datetime.now() - started).total_seconds()), "result": result, "message": message}
    STATE["runs"][tid] = run
    _save_state()
    RUN_LOG.parent.mkdir(exist_ok=True)
    with RUN_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(run) + "\n")


def start():
    if os.getenv("VAAHINI_SCHEDULER", "on").lower() == "off" or scheduler.running:
        return
    if "requests_mtime" not in STATE and REQUESTS_FILE.exists():
        STATE["requests_mtime"] = REQUESTS_FILE.stat().st_mtime
        _save_state()
    first = datetime.now() + timedelta(minutes=1)
    for tid, t in TRIGGERS.items():
        kwargs = {"next_run_time": first} if isinstance(t["trigger"], IntervalTrigger) else {}
        scheduler.add_job(_execute, t["trigger"], args=[tid], id=tid, max_instances=1, coalesce=True,
                          misfire_grace_time=600, replace_existing=True, **kwargs)
    scheduler.add_job(notifications.sync, IntervalTrigger(minutes=1), id="notify_sync", max_instances=1,
                      coalesce=True, replace_existing=True, next_run_time=datetime.now() + timedelta(seconds=20))
    scheduler.start()


def stop():
    if scheduler.running:
        scheduler.shutdown(wait=False)


def run_now(tid):
    threading.Thread(target=_execute, args=(tid,), daemon=True).start()


def set_paused(tid, paused):
    (scheduler.pause_job if paused else scheduler.resume_job)(tid)


def list_triggers():
    out = []
    for tid, t in TRIGGERS.items():
        job = scheduler.get_job(tid) if scheduler.running else None
        out.append({
            "id": tid, "name": t["name"], "use_case": t["use_case"], "schedule": t["schedule"], "what": t["what"],
            "running": _running[tid].locked(),
            "paused": bool(job) and job.next_run_time is None,
            "next_run": job.next_run_time.isoformat() if job and job.next_run_time else None,
            "last": STATE.get("runs", {}).get(tid),
        })
    return out


def history(limit=40):
    if not RUN_LOG.exists():
        return []
    lines = RUN_LOG.read_text(encoding="utf-8").strip().splitlines()[-limit:]
    return [json.loads(x) for x in reversed(lines) if x.strip()]
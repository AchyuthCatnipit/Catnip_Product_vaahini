"""Data from local files: AI token log, bot run log, UC2 challan registry."""
import json
import re
from collections import Counter, defaultdict
from datetime import datetime

from ..config import ROOT

LOGS = ROOT / "logs"
REGISTRY = ROOT / "vaahini-grn" / "output" / "challan_registry.json"


def _ts(text):
    try:
        return datetime.strptime(text.strip()[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def ai_usage():
    f = LOGS / "ai_usage.log"
    calls = []
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = [p.strip() for p in line.split("|")]
            total = re.search(r"total=(\d+)", line)
            if len(parts) < 4 or not total or not _ts(parts[0]):
                continue
            calls.append({"time": _ts(parts[0]).isoformat(), "task": parts[1], "item": parts[2],
                          "model": parts[3], "tokens": int(total.group(1))})
    by_task, by_model, by_day = Counter(), Counter(), Counter()
    for c in calls:
        by_task[c["task"]] += c["tokens"]
        by_model[c["model"]] += c["tokens"]
        by_day[c["time"][:10]] += c["tokens"]
    return {"total_tokens": sum(by_task.values()), "calls": len(calls),
            "by_task": dict(by_task), "by_model": dict(by_model),
            "by_day": [{"day": d, "tokens": t} for d, t in sorted(by_day.items())],
            "recent": calls[-20:][::-1]}


def bot_runs(limit=50):
    f = LOGS / "bot_runs.jsonl"
    runs = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []
    runs.sort(key=lambda r: r["started"], reverse=True)
    status = Counter(r["status"] for r in runs)
    per_bot = defaultdict(lambda: {"PASS": 0, "FAIL": 0})
    for r in runs:
        per_bot[r["bot"]][r["status"]] += 1
    return {"total": len(runs), "passed": status.get("PASS", 0), "failed": status.get("FAIL", 0),
            "per_bot": [{"bot": b, **c} for b, c in per_bot.items()], "recent": runs[:limit]}


def challans():
    entries = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else []
    return {"by_status": dict(Counter(e["status"] for e in entries)),
            "documents": [{"challan_no": e.get("challan_no"), "po": e.get("po_reference"),
                           "vendor": e.get("vendor"), "source": e["source"], "received": e["received"],
                           "status": e["status"], "issues": e.get("issues", []),
                           "receipt": e.get("receipt"), "backorder": e.get("backorder")}
                          for e in sorted(entries, key=lambda x: x["received"], reverse=True)]}
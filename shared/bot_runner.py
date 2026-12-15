"""Runs a bot command, shows its output live, and records the run for the monitoring dashboard.

Usage from code : run_and_record("UC1 step 9", ["python", "-m", "robot", ...])
Usage from shell: python -m shared.bot_runner "UC1 step 9" python -m robot --pythonpath . vaahini-po\\uc1_delivery_followup.robot
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "logs" / "bot_runs.jsonl"


def run_and_record(name, cmd):
    if cmd and cmd[0].lower() in ("python", "python.exe", "py"):
        cmd = [sys.executable] + list(cmd[1:])   # always use this project's .venv Python
    started = datetime.now().isoformat(timespec="seconds")
    start = time.time()
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    tail = []
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in proc.stdout:
        print(line, end="")
        tail = (tail + [line.rstrip()])[-15:]
    rc = proc.wait()
    record = {"bot": name, "started": started, "duration_s": round(time.time() - start, 1),
              "status": "PASS" if rc == 0 else "FAIL", "return_code": rc,
              "error_tail": [] if rc == 0 else tail}
    RUNS.parent.mkdir(parents=True, exist_ok=True)
    with RUNS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return rc


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(run_and_record(sys.argv[1], sys.argv[2:]))
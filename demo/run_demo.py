"""Runs the VAAHINI demo stage by stage, stopping at the two human approval points.

  python demo\\run_demo.py reset     -> fresh start
  python demo\\run_demo.py uc1       -> UC1 steps 1-7, pauses for Procurement Manager
  python demo\\run_demo.py uc2       -> UC2 steps 1-6, pauses for Warehouse
  python demo\\run_demo.py finish    -> UC2 steps 8-9 (reorder) + UC1 step 9 (late deliveries)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
sys.path.insert(0, str(ROOT))
from shared.bot_runner import run_and_record  # noqa: E402


def robot(name, path):
    return [PY, "-m", "robot", "--pythonpath", ".", "--outputdir", f"logs/robot/{name}", path]


STAGES = {
    "reset": [("Reset demo data", [PY, "demo/reset_demo.py"])],
    "uc1": [
        ("UC1 test data: purchase requests", [PY, "vaahini-po/create_sample_requests.py"]),
        ("UC1 steps 1-4: validate requests, create draft RFQs", robot("uc1_rfqs", "vaahini-po/uc1_create_rfqs.robot")),
        ("UC1 step 5: email RFQs to vendors", robot("uc1_send", "vaahini-po/uc1_send_rfqs.robot")),
        ("UC1 test data: supplier quotation replies", [PY, "vaahini-po/create_sample_quotes.py"]),
        ("UC1 step 6: read replies, match to RFQs", robot("uc1_read", "vaahini-po/uc1_read_quotes.robot")),
        ("UC1 step 6: AI extracts quotations", robot("uc1_extract", "vaahini-po/uc1_extract_quotes.robot")),
        ("UC1 step 7: CrewAI comparison -> wait for approval", [PY, "vaahini-po/uc1_approval_flow.py", "start"]),
    ],
    "uc2": [
        ("UC2 test data: delivery challans", [PY, "vaahini-grn/create_sample_challans.py"]),
        ("UC2 steps 1-2: pending POs, collect challans", robot("uc2_collect", "vaahini-grn/uc2_collect_challans.robot")),
        ("UC2 step 3: AI reads challans", robot("uc2_extract", "vaahini-grn/uc2_extract_challans.robot")),
        ("UC2 steps 4-5: validate, flag exceptions", robot("uc2_validate", "vaahini-grn/uc2_validate_challans.robot")),
        ("UC2 step 6: prepare receipts -> wait for warehouse", [PY, "vaahini-grn/uc2_receipt_flow.py", "start"]),
    ],
    "finish": [
        ("UC2 steps 8-9: stock check, replenishment RFQs", robot("uc2_reorder", "vaahini-grn/uc2_reorder.robot")),
        ("UC1 step 9: late delivery reminders", robot("uc1_followup", "vaahini-po/uc1_delivery_followup.robot")),
    ],
}

NEXT = {
    "reset": "python demo\\run_demo.py uc1",
    "uc1": 'python vaahini-po\\uc1_approval_flow.py approve --by "Procurement Manager" --comment "OK"\n'
           "   then: python demo\\run_demo.py uc2",
    "uc2": 'python vaahini-grn\\uc2_receipt_flow.py approve --by "Warehouse Supervisor"\n'
           "   then: python demo\\run_demo.py finish",
    "finish": "Demo complete - check Odoo, Mailpit and the reports in */output/",
}


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    if stage not in STAGES:
        print(__doc__)
        return
    for title, cmd in STAGES[stage]:
        print(f"\n{'=' * 78}\n>>> {title}\n{'=' * 78}")
        if run_and_record(title, cmd) != 0:
            print(f"\nSTOPPED: '{title}' failed. Fix it, then re-run: python demo\\run_demo.py {stage}")
            sys.exit(1)
    print(f"\n{'=' * 78}\nStage '{stage}' done. NEXT:\n   {NEXT[stage]}\n{'=' * 78}")


if __name__ == "__main__":
    main()
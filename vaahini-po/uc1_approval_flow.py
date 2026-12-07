"""Use Case 1 - Step 7 (part B): LangGraph workflow that pauses for Procurement Manager approval.

Commands:
  python vaahini-po\\uc1_approval_flow.py start
  python vaahini-po\\uc1_approval_flow.py status
  python vaahini-po\\uc1_approval_flow.py approve --by "Name" --comment "text"
  python vaahini-po\\uc1_approval_flow.py reject  --by "Name" --comment "reason"
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import TypedDict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402
from langgraph.types import Command, interrupt  # noqa: E402

import compare_quotes as cq  # noqa: E402

OUT = HERE / "output"
QUOTES = OUT / "quotes_extracted.json"
REQUESTS = HERE / "input" / "purchase_requests.xlsx"
DB = OUT / "uc1_workflow.db"
THREAD_FILE = OUT / "uc1_current_thread.txt"


class FlowState(TypedDict, total=False):
    comparison: list
    recommendations: list
    tokens: int
    checked: dict
    report_path: str
    decision: str
    decided_by: str
    comment: str
    decided_at: str
    status: str


def _post_note(rfq_names, body):
    odoo = cq._client()
    for r in odoo.search_read("purchase.order", [["name", "in", list(rfq_names)]], ["id"]):
        odoo.call("purchase.order", "message_post", [r["id"]], body=body,
                  message_type="comment", subtype_xmlid="mail.mt_note")


# ---------------------------------------------------------------- nodes
def compare(state):
    comparison = cq.build_comparison(str(QUOTES), str(REQUESTS))
    crew = cq.run_supplier_comparison_crew(comparison)
    checked = cq.check_recommendations(comparison, crew)
    report = cq.save_comparison(comparison, crew, checked, str(OUT))
    return {"comparison": comparison, "recommendations": crew["recommendations"],
            "tokens": crew["tokens"], "checked": checked, "report_path": report,
            "status": "compared"}


def post_to_odoo(state):
    checked = state["checked"]
    rows = "<br/>".join(
        f"{s['product']} x {s['qty']:g} &rarr; <b>{s['vendor']}</b> ({s['rfq']}) "
        f"Rs {s['total_incl_gst']:,.2f}" for s in checked["selection"])
    warnings = "<br/>".join(checked["warnings"]) or "None"
    body = (f"<p><b>Supplier comparison ready - awaiting Procurement Manager approval</b></p>"
            f"<p>{rows}</p><p>Grand total incl. GST: <b>Rs {checked['grand_total']:,.2f}</b></p>"
            f"<p>Automated checks: {warnings}</p>")
    all_rfqs = {q["rfq"] for p in state["comparison"] for q in p["quotes"]}
    _post_note(all_rfqs, body)

    # To-Do activity for the Procurement Manager (admin user) on the first selected RFQ
    odoo = cq._client()
    try:
        admin = odoo.search_read("res.users", [["login", "=", "admin"]], ["id"], limit=1)
        first = min(s["rfq"] for s in checked["selection"])
        po = odoo.search_read("purchase.order", [["name", "=", first]], ["id"], limit=1)
        odoo.call("purchase.order", "activity_schedule", [po[0]["id"]],
                  act_type_xmlid="mail.mail_activity_data_todo",
                  summary="Approve supplier selection (UC1)",
                  note=f"Supplier comparison report: {state['report_path']}",
                  user_id=admin[0]["id"])
    except Exception as e:  # activity is a convenience; never block the workflow
        print(f"  (could not create Odoo activity: {e})")
    return {"status": "awaiting_approval"}


def wait_for_approval(state):
    answer = interrupt({"question": "Approve supplier selection?",
                        "grand_total": state["checked"]["grand_total"],
                        "report": state["report_path"]})
    return {"decision": answer.get("decision"), "decided_by": answer.get("by"),
            "comment": answer.get("comment", ""),
            "decided_at": datetime.now().isoformat(timespec="seconds")}


def record_decision(state):
    decision = state["decision"]
    selected = {s["rfq"] for s in state["checked"]["selection"]}
    all_rfqs = {q["rfq"] for p in state["comparison"] for q in p["quotes"]}
    body = (f"<p><b>Supplier selection {decision.upper()}</b> by {state['decided_by']} "
            f"on {state['decided_at']}</p><p>Comment: {state['comment'] or '-'}</p>"
            f"<p>Selected RFQs: {', '.join(sorted(selected))}</p>")
    _post_note(all_rfqs, body)
    (OUT / "approval_decision.json").write_text(json.dumps({
        "decision": decision, "by": state["decided_by"], "at": state["decided_at"],
        "comment": state["comment"], "selection": state["checked"]["selection"],
        "grand_total": state["checked"]["grand_total"]}, indent=2), encoding="utf-8")
    return {"status": decision}


# ---------------------------------------------------------------- graph
def build_app(checkpointer):
    g = StateGraph(FlowState)
    g.add_node("compare", compare)
    g.add_node("post_to_odoo", post_to_odoo)
    g.add_node("wait_for_approval", wait_for_approval)
    g.add_node("record_decision", record_decision)
    g.add_edge(START, "compare")
    g.add_edge("compare", "post_to_odoo")
    g.add_edge("post_to_odoo", "wait_for_approval")
    g.add_edge("wait_for_approval", "record_decision")
    g.add_edge("record_decision", END)  # Step 8 (confirm POs) will plug in here
    return g.compile(checkpointer=checkpointer)


def _show_selection(values):
    checked = values.get("checked", {})
    for s in checked.get("selection", []):
        print(f"  {s['product_code']} -> {s['vendor']} ({s['rfq']}) Rs {s['total_incl_gst']:,.2f}")
    print(f"  Grand total incl. GST: Rs {checked.get('grand_total', 0):,.2f}")
    print(f"  Warnings: {checked.get('warnings', [])}")
    print(f"  Report: {values.get('report_path')}")


def main():
    parser = argparse.ArgumentParser(description="UC1 approval workflow")
    parser.add_argument("command", choices=["start", "status", "approve", "reject"])
    parser.add_argument("--by", default="Procurement Manager")
    parser.add_argument("--comment", default="")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, check_same_thread=False)
    app = build_app(SqliteSaver(conn))

    if args.command == "start":
        thread = f"uc1-{datetime.now():%Y%m%d-%H%M%S}"
        THREAD_FILE.write_text(thread, encoding="utf-8")
        cfg = {"configurable": {"thread_id": thread}}
        print(f"Starting workflow {thread} ... (CrewAI comparison takes about a minute)")
        app.invoke({"status": "started"}, cfg)
        print("\nSupplier selection:")
        _show_selection(app.get_state(cfg).values)
        print("\nPAUSED - waiting for Procurement Manager approval.")
        print('Approve: python vaahini-po\\uc1_approval_flow.py approve --by "Your Name" --comment "OK"')
        print('Reject : python vaahini-po\\uc1_approval_flow.py reject --by "Your Name" --comment "reason"')
        return

    if not THREAD_FILE.exists():
        print("No workflow started yet. Run: start")
        return
    thread = THREAD_FILE.read_text(encoding="utf-8").strip()
    cfg = {"configurable": {"thread_id": thread}}
    state = app.get_state(cfg)

    if args.command == "status":
        print(f"Workflow : {thread}")
        print(f"Status   : {state.values.get('status')}")
        print(f"Next step: {list(state.next) or 'finished'}")
        if state.values.get("decision"):
            print(f"Decision : {state.values['decision']} by {state.values['decided_by']} "
                  f"at {state.values['decided_at']}")
        _show_selection(state.values)
        return

    if "wait_for_approval" not in state.next:
        print(f"Nothing is waiting for approval (status: {state.values.get('status')}).")
        return
    decision = "approved" if args.command == "approve" else "rejected"
    app.invoke(Command(resume={"decision": decision, "by": args.by, "comment": args.comment}), cfg)
    final = app.get_state(cfg).values
    print(f"Workflow {thread}: {final['status'].upper()} by {final['decided_by']} at {final['decided_at']}")
    print(f"Decision saved to {OUT / 'approval_decision.json'} and posted on the RFQs in Odoo.")


if __name__ == "__main__":
    main()
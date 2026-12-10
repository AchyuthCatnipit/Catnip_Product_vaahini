"""Use Case 2 - Steps 6 & 7: LangGraph workflow - prepare receipts, wait for warehouse, receive in Odoo.

Commands:
  python vaahini-grn\\uc2_receipt_flow.py start
  python vaahini-grn\\uc2_receipt_flow.py status
  python vaahini-grn\\uc2_receipt_flow.py approve --by "Warehouse" [--reject CHALLAN ...] [--adjust "CHALLAN:CODE=QTY" ...]
  python vaahini-grn\\uc2_receipt_flow.py reject  --by "Warehouse" --comment "reason"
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

import grn_library as gl  # noqa: E402
import receive_goods as rg  # noqa: E402

OUT = HERE / "output"
DB = OUT / "uc2_workflow.db"
THREAD_FILE = OUT / "uc2_current_thread.txt"


class FlowState(TypedDict, total=False):
    proposals: list
    decision: str
    decided_by: str
    comment: str
    rejects: list
    adjustments: list
    decided_at: str
    results: list
    stock: dict
    status: str


def prepare(state):
    proposals = rg.prepare_receipts()
    return {"proposals": proposals, "status": "prepared" if proposals else "nothing_to_receive"}


def has_work(state):
    return "notify" if state.get("proposals") else END


def notify(state):
    odoo = gl._client()
    for p in state["proposals"]:
        lines = "<br/>".join(f"{l['product']}: {l['note']}" for l in p["lines"]) or p["reason"]
        rg._po_note(odoo, p["po"], f"<p><b>Challan {p['challan_no']} received at gate</b> - "
                                   f"awaiting warehouse confirmation ({p['action']}).</p><p>{lines}</p>")
    try:
        admin = odoo.search_read("res.users", [["login", "=", "admin"]], ["id"], limit=1)
        po = odoo.search_read("purchase.order", [["name", "=", state["proposals"][0]["po"]]], ["id"], limit=1)
        odoo.call("purchase.order", "activity_schedule", [po[0]["id"]],
                  act_type_xmlid="mail.mail_activity_data_todo",
                  summary="Confirm goods receipt (UC2)",
                  note=f"{len(state['proposals'])} challan(s) waiting for physical count confirmation",
                  user_id=admin[0]["id"])
    except Exception as e:
        print(f"  (could not create Odoo activity: {e})")
    return {"status": "awaiting_warehouse"}


def wait_for_warehouse(state):
    answer = interrupt({"question": "Confirm physical count and receive goods?",
                        "challans": [p["challan_no"] for p in state["proposals"]]})
    return {"decision": answer["decision"], "decided_by": answer["by"],
            "comment": answer.get("comment", ""), "rejects": answer.get("rejects", []),
            "adjustments": answer.get("adjustments", []),
            "decided_at": datetime.now().isoformat(timespec="seconds")}


def apply_decision(state):
    proposals = rg.apply_adjustments(state["proposals"], state["rejects"], state["adjustments"])
    results, codes = [], set()
    for p in proposals:
        if state["decision"] == "rejected":
            results.append(rg.reject(p, state["decided_by"], state["comment"] or "Rejected by warehouse"))
        elif p["action"] in ("reject", "manual review"):
            results.append(rg.reject(p, state["decided_by"], p["reason"]))
        else:
            results.append(rg.receive(p, state["decided_by"]))
            codes.update(l["code"] for l in p["lines"])
    try:  # close the warehouse To-Do
        odoo = gl._client()
        for a in odoo.search_read("mail.activity", [["summary", "ilike", "Confirm goods receipt"]], ["id"]):
            odoo.call("mail.activity", "action_feedback", [a["id"]], feedback="Done via VAAHINI workflow")
    except Exception:
        pass
    stock = rg.stock_on_hand(codes) if codes else {}
    (OUT / "receipt_results.json").write_text(json.dumps(
        {"decision": state["decision"], "by": state["decided_by"], "at": state["decided_at"],
         "results": results, "stock_after": stock}, indent=2), encoding="utf-8")
    return {"results": results, "stock": stock, "status": "done"}


def build_app(checkpointer):
    g = StateGraph(FlowState)
    g.add_node("prepare", prepare)
    g.add_node("notify", notify)
    g.add_node("wait_for_warehouse", wait_for_warehouse)
    g.add_node("apply_decision", apply_decision)
    g.add_edge(START, "prepare")
    g.add_conditional_edges("prepare", has_work, {"notify": "notify", END: END})
    g.add_edge("notify", "wait_for_warehouse")
    g.add_edge("wait_for_warehouse", "apply_decision")
    g.add_edge("apply_decision", END)
    return g.compile(checkpointer=checkpointer)


def _show_proposals(proposals):
    for p in proposals:
        print(f"\n  {p['challan_no']} | PO {p['po']} | {p['vendor']} | receipt {p['picking']} | {p['action'].upper()}"
              + (f" - {p['reason']}" if p["reason"] else ""))
        for l in p["lines"]:
            print(f"      {l['product']}: pending {l['pending']:g}, delivered {l['delivered']:g} -> {l['note']}")
        for r in p["rejected_items"]:
            print(f"      REJECT {r['item']} x {r['qty']:g} - {r['note']}")


def _show_results(values):
    for r in values.get("results", []):
        print(f"  {r['challan_no']} | PO {r['po']} | receipt {r['receipt']} | {r['result']} | backorder {r['backorder']}")
    if values.get("stock"):
        print("\n  Stock on hand now:")
        for code, qty in values["stock"].items():
            print(f"    {code}: {qty:g}")


def main():
    parser = argparse.ArgumentParser(description="UC2 goods receipt workflow")
    parser.add_argument("command", choices=["start", "status", "approve", "reject"])
    parser.add_argument("--by", default="Warehouse Supervisor")
    parser.add_argument("--comment", default="")
    parser.add_argument("--reject", nargs="*", default=[], dest="rejects")
    parser.add_argument("--adjust", nargs="*", default=[], dest="adjustments")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    app = build_app(SqliteSaver(sqlite3.connect(DB, check_same_thread=False)))

    if args.command == "start":
        thread = f"uc2-{datetime.now():%Y%m%d-%H%M%S}"
        THREAD_FILE.write_text(thread, encoding="utf-8")
        cfg = {"configurable": {"thread_id": thread}}
        app.invoke({"status": "started"}, cfg)
        values = app.get_state(cfg).values
        if not values.get("proposals"):
            print("Nothing to receive - no matched/exception challans waiting.")
            return
        print(f"Workflow {thread} - receipt proposals:")
        _show_proposals(values["proposals"])
        print("\nPAUSED - waiting for warehouse confirmation.")
        print('Approve: python vaahini-grn\\uc2_receipt_flow.py approve --by "Warehouse Supervisor"')
        print('   options: --reject CHALLAN_NO   --adjust "CHALLAN_NO:PRODUCT_CODE=QTY"')
        return

    if not THREAD_FILE.exists():
        print("No workflow started yet. Run: start")
        return
    thread = THREAD_FILE.read_text(encoding="utf-8").strip()
    cfg = {"configurable": {"thread_id": thread}}
    state = app.get_state(cfg)

    if args.command == "status":
        print(f"Workflow : {thread}\nStatus   : {state.values.get('status')}\n"
              f"Next step: {list(state.next) or 'finished'}")
        if state.values.get("decision"):
            print(f"Decision : {state.values['decision']} by {state.values['decided_by']} at {state.values['decided_at']}")
        _show_results(state.values)
        return

    if "wait_for_warehouse" not in state.next:
        print(f"Nothing is waiting for confirmation (status: {state.values.get('status')}).")
        return
    decision = "approved" if args.command == "approve" else "rejected"
    app.invoke(Command(resume={"decision": decision, "by": args.by, "comment": args.comment,
                               "rejects": args.rejects, "adjustments": args.adjustments}), cfg)
    final = app.get_state(cfg).values
    print(f"Workflow {thread}: {decision.upper()} by {final['decided_by']} at {final['decided_at']}\n")
    _show_results(final)
    print(f"\n  Registry: {gl.registry_summary()}")


if __name__ == "__main__":
    main()
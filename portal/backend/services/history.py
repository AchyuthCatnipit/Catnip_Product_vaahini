"""Approvals history: every approval / rejection / task with a snapshot of what was decided."""
import json
from datetime import datetime, timedelta

from ..config import ROOT
from .odoo_data import odoo
import re

ACTIONS = ROOT / "logs" / "portal_actions.jsonl"
DETAILS = ROOT / "logs" / "approval_details.jsonl"
FILES = {"uc1": ROOT / "vaahini-po" / "output" / "approval_decision.json",
         "uc2": ROOT / "vaahini-grn" / "output" / "receipt_results.json"}
TYPE = {"uc1": "PO approval", "uc2": "Goods receipt", "task": "Task", "lowstock": "Low-stock reorder"}
IST = timedelta(hours=5, minutes=30)
FMT = "%Y-%m-%d %H:%M:%S"


def _jsonl(path):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _dt(text):
    try:
        return datetime.fromisoformat(str(text)[:19])
    except (TypeError, ValueError):
        return None


def _summary(flow, data):
    if flow == "uc1":
        sel = data.get("selection") or []
        return {"items": [f"{s.get('product', '')} × {float(s.get('qty') or 0):g} → {s.get('vendor', '')} "
                          f"({s.get('rfq', '')}) Rs {float(s.get('total_incl_gst') or 0):,.2f}" for s in sel],
                "pos": sorted({s["rfq"] for s in sel if s.get("rfq")}),
                "vendors": sorted({s["vendor"] for s in sel if s.get("vendor")}),
                "amount": data.get("grand_total")}
    res = data.get("results") or []
    items = []
    for r in res:
        t = f"{r.get('challan_no', '')} → {r.get('po', '')} · {r.get('receipt', '-')} · {r.get('result', '')}"
        if r.get("backorder") not in (None, "", "-"):
            t += f" · backorder {r['backorder']}"
        items.append(t)
    stock = data.get("stock_after") or {}
    if stock:
        items.append("Stock after: " + ", ".join(f"{k} {float(v):g}" for k, v in stock.items()))
    return {"items": items, "pos": sorted({r["po"] for r in res if r.get("po")}), "vendors": [], "amount": None}


def snapshot(key):
    """Call right after a UC1 / UC2 decision: keep a permanent copy of what was decided."""
    path = FILES.get(key)
    if not path or not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return
    at = _dt(data.get("at"))
    if not at or abs((datetime.now() - at).total_seconds()) > 600:
        return  # file is from an older decision
    DETAILS.parent.mkdir(exist_ok=True)
    with DETAILS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"flow": key, "at": data.get("at"), **_summary(key, data)}) + "\n")


def _from_odoo(flow, at):
    """Older decisions without a snapshot: what the ERP shows was confirmed / received at that moment."""
    try:
        start = (at - IST - timedelta(minutes=3)).strftime(FMT)
        end = (at - IST + timedelta(minutes=3)).strftime(FMT)
        o = odoo()
        if flow == "uc1":
            pos = o.search_read("purchase.order", [["state", "in", ["purchase", "done"]],
                                                   ["date_approve", ">=", start], ["date_approve", "<=", end]],
                                ["name", "partner_id", "amount_total"])
            return {"items": [f"{p['name']} · {p['partner_id'][1]} · Rs {p['amount_total']:,.2f}" for p in pos],
                    "pos": [p["name"] for p in pos], "vendors": sorted({p["partner_id"][1] for p in pos}),
                    "amount": round(sum(p["amount_total"] for p in pos), 2) if pos else None}
        picks = o.search_read("stock.picking", [["picking_type_code", "=", "incoming"], ["state", "=", "done"],
                                                ["date_done", ">=", start], ["date_done", "<=", end]],
                              ["name", "origin", "partner_id"])
        return {"items": [f"{k['name']} · {k.get('origin') or '-'} · {k['partner_id'][1] if k['partner_id'] else ''}" for k in picks],
                "pos": sorted({k["origin"] for k in picks if k.get("origin")}), "vendors": [], "amount": None}
    except Exception:
        return {}


WHO = {"procurement_manager": "Procurement Manager", "management": "Management",
       "warehouse_supervisor": "Warehouse Supervisor", "purchase_executive": "Purchase Executive"}


def _since(workflow):
    m = re.search(r"(\d{8}-\d{6})", workflow or "")
    try:
        return datetime.strptime(m.group(1), "%Y%m%d-%H%M%S") if m else None
    except ValueError:
        return None


def _waiting(since):
    if not since:
        return ""
    mins = int((datetime.now() - since).total_seconds() // 60)
    if mins < 60:
        return f"waiting {max(mins, 0)} min"
    if mins < 1440:
        return f"waiting {mins // 60} h {mins % 60} min"
    return f"waiting {mins // 1440} day(s)"


def pending_rows():
    """Approvals still waiting for someone - shown at the top of the history with the stage."""
    from . import approvals
    try:
        items = approvals.pending_list(force=False)
    except Exception:
        return []
    rows = []
    for x in items:
        if not x.get("pending"):
            continue
        flow = x.get("key", "")
        deciders = x.get("deciders") or []
        who = " or ".join(WHO.get(d, d) for d in deciders) or "-"
        if flow == "uc1" and deciders == ["management"]:
            stage = "Management - step 2 of 2 (PM already approved)"
        elif flow == "uc1":
            stage = f"{who} - step 1"
        else:
            stage = who
        details = x.get("details") or ""
        total = re.search(r"Grand total incl\. GST: Rs ([\d,\.]+)", details)
        lines = [l.strip() for l in details.splitlines() if "->" in l or " | " in l]
        since = _since(x.get("workflow"))
        rows.append({"id": f"p-{x.get('workflow') or flow}", "at": since.isoformat(timespec="seconds") if since else None,
                     "user": "", "flow": flow, "type": TYPE.get(flow, flow), "workflow": x.get("workflow") or "",
                     "decision": "Pending", "pending_with": stage, "waiting": _waiting(since),
                     "comment": "", "items": lines[:8] or [x.get("title", "")],
                     "pos": sorted(set(re.findall(r"\bP\d{5}\b", details))), "vendors": [],
                     "amount": float(total.group(1).replace(",", "")) if total else None, "source": "pending"})
    return rows


def history(limit=300):
    actions = _jsonl(ACTIONS)[-limit:]
    details = _jsonl(DETAILS)
    rows = []
    for i, a in enumerate(actions):
        flow = a.get("flow", "")
        at = _dt(a.get("at"))
        row = {"id": i, "at": a.get("at"), "user": a.get("user", ""), "flow": flow, "type": TYPE.get(flow, flow),
               "workflow": a.get("workflow") or "", "comment": a.get("comment") or a.get("feedback") or "",
               "items": [], "pos": [], "vendors": [], "amount": None, "source": ""}
        if flow == "task":
            row["decision"] = "Done"
            row["items"] = [a.get("task", "")]
        else:
            d = a.get("decision", "")
            row["decision"] = {"approve": "Approved", "reject": "Rejected", "approve-level1": "Approved (step 1 of 2)"}.get(d, str(d).capitalize())
            if a.get("ok") is False:
                row["decision"] += " (failed)"
            snap = next((x for x in details if x.get("flow") == flow and at and _dt(x.get("at"))
                         and abs((_dt(x["at"]) - at).total_seconds()) <= 180), None)
            if snap:
                row.update(items=list(snap.get("items", [])), pos=snap.get("pos", []),
                           vendors=snap.get("vendors", []), amount=snap.get("amount"), source="snapshot")
            elif at and row["decision"] == "Approved":
                row.update(_from_odoo(flow, at))
                row["source"] = "erp"
            if a.get("rejects"):
                row["items"].append("Rejected challans: " + ", ".join(map(str, a["rejects"])))
            if a.get("adjustments"):
                row["items"].append("Quantity changes: " + ", ".join(map(str, a["adjustments"])))
        row["pending_with"], row["waiting"] = "", ""
        rows.append(row)

    rows.reverse()
    rows = pending_rows() + rows   # waiting items first, then newest decisions
    names = sorted({n for r in rows for n in r["pos"]})
    ids = {p["name"]: p["id"] for p in odoo().search_read("purchase.order", [["name", "in", names]], ["name"])} if names else {}
    for r in rows:
        r["po_links"] = [{"name": n, "id": ids.get(n)} for n in r["pos"]]
    return rows
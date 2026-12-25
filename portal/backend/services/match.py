"""PR -> PO -> Goods Receipt (-> Invoice) match: one row per requested product line.

Step 1 (PR vs PO):     requested quantity  = ordered quantity on the confirmed PO?
Step 2 (PO vs Receipt): ordered quantity   = received quantity in Odoo?
Step 3 (Invoice):       shown from Odoo's invoiced quantity; the full check is added when the
                        invoice use case is integrated.
"""
import json
import re
from datetime import datetime

from ..config import ROOT
from .odoo_data import odoo

HISTORY = ROOT / "logs" / "purchase_requests.jsonl"
ITEM_RE = re.compile(r"^\s*(\S+)\s+x\s+([\d.]+)")
LIVE = ("purchase", "done")


def _requests():
    if not HISTORY.exists():
        return []
    out = []
    for line in HISTORY.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _code(product_name):
    return product_name.split("]")[0].strip("[") if product_name.startswith("[") else product_name


def _eq(a, b):
    return abs((a or 0) - (b or 0)) < 1e-6


def _pr_check(requested, ordered, has_po, has_open_rfq):
    if requested is None:
        return "No PR", "default"
    if not has_po:
        return ("Waiting for quotes / approval", "info") if has_open_rfq else ("Not ordered", "error")
    return ("Matched", "success") if _eq(requested, ordered) else (f"Differs ({ordered:g} ordered)", "warning")


def _receipt_check(ordered, received, has_po):
    if not has_po:
        return "-", "default"
    if received <= 0:
        return "Waiting for delivery", "info"
    if _eq(received, ordered):
        return "Fully received", "success"
    if received < ordered:
        return f"Short - {ordered - received:g} on backorder", "warning"
    return f"Excess - {received - ordered:g} extra", "error"


def _invoice_check(received, invoiced, has_po):
    if not has_po:
        return "-", "default"
    if invoiced <= 0:
        return "Not invoiced yet", "default"
    if _eq(invoiced, received):
        return "Matched", "success"
    if invoiced > received:
        return f"Billed {invoiced - received:g} more than received", "error"
    return f"Partly billed ({invoiced:g})", "info"


def match(limit_batches=100):
    o = odoo()
    reqs = _requests()[-limit_batches:]
    pos = o.search_read("purchase.order", [["origin", "=like", "UC1 PR-%"]],
                        ["id", "name", "origin", "state", "partner_id", "date_order"], order="id desc")
    po_by_id = {p["id"]: p for p in pos}
    lines = o.search_read("purchase.order.line", [["order_id", "in", list(po_by_id)]],
                          ["order_id", "product_id", "product_qty", "qty_received", "qty_invoiced", "price_unit"]) \
        if po_by_id else []

    # group order lines by (batch, product code)
    groups = {}
    for l in lines:
        po = po_by_id[l["order_id"][0]]
        m = re.search(r"(PR-\d{8}-\d{6})", po.get("origin") or "")
        if not m:
            continue
        groups.setdefault((m.group(1), _code(l["product_id"][1])), []).append((po, l))

    rows = []
    for r in reversed(reqs):
        for item in r.get("items", []):
            m = ITEM_RE.match(item)
            if not m:
                continue
            code, requested = m.group(1), float(m.group(2))
            found = groups.get((r["batch"], code), [])
            live = [(po, l) for po, l in found if po["state"] in LIVE]
            has_open = any(po["state"] in ("draft", "sent", "to approve") for po, _ in found)
            ordered = sum(l["product_qty"] for _, l in live)
            received = sum(l["qty_received"] for _, l in live)
            invoiced = sum(l.get("qty_invoiced") or 0 for _, l in live)
            product = (live or found)[0][1]["product_id"][1] if (live or found) else code
            pr, pr_tone = _pr_check(requested, ordered, bool(live), has_open)
            rc, rc_tone = _receipt_check(ordered, received, bool(live))
            inv, inv_tone = _invoice_check(received, invoiced, bool(live))
            if pr == "Not ordered":
                overall, tone = "Not ordered", "default"
            elif live and pr_tone == "success" and rc_tone == "success":
                overall, tone = "Matched (2-step)", "success"
            elif "error" in (pr_tone, rc_tone):
                overall, tone = "Mismatch", "error"
            elif pr_tone == "warning" or rc_tone == "warning":
                overall, tone = "Check", "warning"
            else:
                overall, tone = "In progress", "info"
            rows.append({
                "id": f"{r['batch']}-{code}",
                "batch": r["batch"], "at": r.get("at"), "requested_by": r.get("by", ""),
                "product": product, "product_code": code,
                "requested": requested, "ordered": ordered if live else None,
                "received": received if live else None, "invoiced": invoiced if live else None,
                "pos": [{"name": po["name"], "id": po["id"], "vendor": po["partner_id"][1]} for po, _ in live],
                "rfqs": len({po["id"] for po, _ in found}),
                "pr_check": pr, "pr_tone": pr_tone,
                "receipt_check": rc, "receipt_tone": rc_tone,
                "invoice_check": inv, "invoice_tone": inv_tone,
                "overall": overall, "overall_tone": tone,
            })
    return rows

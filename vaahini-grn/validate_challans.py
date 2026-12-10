"""Use Case 2 - Steps 4 & 5: validate extracted challans against Odoo POs and flag exceptions."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import grn_library as gl  # noqa: E402

VALIDATED = HERE / "output" / "validated"
MATCH_THRESHOLD = 0.6
DONE_STATUSES = {"matched", "exception", "duplicate", "received", "rejected"}


# ---------------------------------------------------------------- text helpers
def _tokens(text):
    return set(re.findall(r"[a-z0-9.]+", (text or "").lower().replace("x", " x ").replace(" x ", "x")))


def _code_of(product_name):
    m = re.match(r"\[([^\]]+)\]", product_name or "")
    return m.group(1).strip().upper() if m else None


def _name_without_code(product_name):
    return re.sub(r"^\[[^\]]+\]\s*", "", product_name or "")


def _same_company(a, b):
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb) and len(ta & tb) / len(tb) >= MATCH_THRESHOLD


def _description_score(challan_desc, product_name):
    """Word overlap; 0 if any size/number in the PO product is missing on the challan."""
    c, p = _tokens(challan_desc), _tokens(_name_without_code(product_name))
    if not p:
        return 0.0
    if any(t for t in p if any(ch.isdigit() for ch in t) and t not in c):
        return 0.0
    return len(c & p) / len(p)


def _when(entry):
    try:
        return datetime.fromisoformat(entry["received"].replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


# ---------------------------------------------------------------- PO helpers
def _po_info(name, pending_by_name):
    """PO from the pending list, or (if not pending) its real state from Odoo."""
    if name in pending_by_name:
        return pending_by_name[name], None
    odoo = gl._client()
    found = odoo.search_read("purchase.order", [["name", "=", name]], ["state", "receipt_status"], limit=1)
    if not found:
        return None, "PO NOT FOUND"
    return None, f"PO NOT AWAITING GOODS (state {found[0]['state']}, receipt {found[0]['receipt_status']})"


def _vendor_email(partner_id):
    return gl._client().read("res.partner", [partner_id], ["email"])[0]["email"] or ""


# ---------------------------------------------------------------- core
def _match_lines(items, po):
    """Match challan items to PO lines (code first, then description). Returns line results."""
    lines = po["lines"]
    used, results = set(), []
    by_code = {_code_of(l["product"]): l for l in lines if _code_of(l["product"])}

    for it in items:
        line, how = None, ""
        code = (it.get("item_code") or "").strip().upper()
        if code:
            line = by_code.get(code)
            how = "code" if line else ""
        else:
            best = max(((l, _description_score(it["description"], l["product"]))
                        for l in lines if l["line_id"] not in used), key=lambda x: x[1], default=(None, 0))
            if best[0] is not None and best[1] >= MATCH_THRESHOLD:
                line, how = best[0], f"description ({best[1]:.0%})"
        qty = it.get("quantity") or 0

        if line is None or line["line_id"] in used:
            results.append({"challan_item": it["description"], "item_code": it.get("item_code"),
                            "po_product": "-", "pending": 0, "delivered": qty, "difference": qty,
                            "status": "WRONG PRODUCT", "matched_by": "-"})
            continue
        used.add(line["line_id"])
        diff = qty - line["pending"]
        status = "OK" if diff == 0 else ("SHORT" if diff < 0 else "EXCESS")
        results.append({"challan_item": it["description"], "item_code": it.get("item_code"),
                        "po_product": line["product"], "po_line_id": line["line_id"],
                        "product_id": line["product_id"], "pending": line["pending"],
                        "delivered": qty, "difference": diff, "status": status, "matched_by": how})

    for l in lines:
        if l["line_id"] not in used and l["pending"] > 0:
            results.append({"challan_item": "-", "item_code": None, "po_product": l["product"],
                            "po_line_id": l["line_id"], "product_id": l["product_id"],
                            "pending": l["pending"], "delivered": 0, "difference": -l["pending"],
                            "status": "NOT DELIVERED", "matched_by": "-"})
    return results


def validate_extracted_challans():
    """Validate every 'extracted' challan (oldest first). Updates the registry."""
    registry = gl._load_registry()
    pending_by_name = {p["po"]: p for p in gl.get_pending_pos()}
    seen_sha = {e["sha256"] for e in registry if e["status"] in DONE_STATUSES}
    seen_no = {(e.get("challan_no"), e.get("vendor")) for e in registry if e["status"] in DONE_STATUSES}
    VALIDATED.mkdir(parents=True, exist_ok=True)
    results = []

    for e in sorted((x for x in registry if x["status"] == "extracted"), key=_when):
        doc = json.loads(Path(e["extracted_file"]).read_text(encoding="utf-8"))
        res = {"doc_id": e["doc_id"], "file": doc["file"], "challan_no": doc["challan_no"],
               "po": doc["po_reference"], "vendor": "-", "source": doc["source"],
               "status": "", "issues": [], "lines": []}

        po, po_problem = _po_info(doc["po_reference"], pending_by_name) if doc["po_reference"] \
            else (None, "PO REFERENCE MISSING")
        vendor = po["vendor"] if po else (doc.get("supplier_name") or "-")
        res["vendor"] = vendor

        # 1. Duplicate check
        if e["sha256"] in seen_sha or (doc["challan_no"], vendor) in seen_no:
            res["status"] = "DUPLICATE"
            res["issues"].append("Same document / challan number already received")
        elif po_problem:
            res["status"] = "EXCEPTION"
            res["issues"].append(po_problem)
        else:
            # 2. Supplier check
            if e["source"] == "email":
                expected = _vendor_email(po["partner_id"]).lower()
                if e["from_email"].lower() != expected:
                    res["issues"].append(f"SENDER MISMATCH ({e['from_email']}, expected {expected})")
            if doc.get("supplier_name") and not _same_company(doc["supplier_name"], po["vendor"]):
                res["issues"].append(f"SUPPLIER NAME MISMATCH ('{doc['supplier_name']}' vs '{po['vendor']}')")
            # 3. Line matching
            res["lines"] = _match_lines(doc["items"], po)
            for status in ("SHORT", "EXCESS", "WRONG PRODUCT", "NOT DELIVERED"):
                if any(l["status"] == status for l in res["lines"]):
                    res["issues"].append(status)
            res["status"] = "EXCEPTION" if res["issues"] else "MATCHED"

        seen_sha.add(e["sha256"])
        seen_no.add((doc["challan_no"], vendor))
        out = VALIDATED / f"{e['doc_id'].replace(':', '_')}.json"
        out.write_text(json.dumps(res, indent=2), encoding="utf-8")
        e.update(status=res["status"].lower(), vendor=vendor, validated_file=str(out),
                 issues=res["issues"])
        results.append(res)

    gl._save_registry(registry)
    return results

def load_all_validated():
    """Every validated challan so far (for a complete report, even when nothing is new)."""
    results = []
    for e in sorted(gl._load_registry(), key=_when):
        if e.get("validated_file") and Path(e["validated_file"]).exists():
            results.append(json.loads(Path(e["validated_file"]).read_text(encoding="utf-8")))
    return results

def count_by_status(results):
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts


def write_exception_report(results, path):
    """Sheet 1: one row per challan. Sheet 2: one row per line."""
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F4E78")
    colours = {"MATCHED": "E2EFDA", "OK": "E2EFDA", "EXCEPTION": "FCE4D6", "SHORT": "FCE4D6",
               "EXCESS": "FFF2CC", "WRONG PRODUCT": "F8CBAD", "NOT DELIVERED": "FCE4D6",
               "DUPLICATE": "D9D9D9"}
    wb = Workbook()

    def sheet(ws, cols, rows, status_idx):
        ws.append([c[0] for c in cols])
        for cell in ws[1]:
            cell.font, cell.fill = head, fill
        for row in rows:
            ws.append(row)
            colour = colours.get(row[status_idx])
            if colour:
                for cell in ws[ws.max_row]:
                    cell.fill = PatternFill("solid", fgColor=colour)
        for i, c in enumerate(cols):
            ws.column_dimensions[chr(65 + i)].width = c[1]

    ws1 = wb.active
    ws1.title = "Challans"
    sheet(ws1, [("Challan", 15), ("PO", 9), ("Vendor", 30), ("Source", 12), ("File", 32),
                ("Status", 12), ("Issues", 70)],
          [[r["challan_no"], r["po"], r["vendor"], r["source"], r["file"], r["status"],
            "; ".join(r["issues"]) or "-"] for r in results], 5)

    ws2 = wb.create_sheet("Lines")
    rows = []
    for r in results:
        for l in r["lines"]:
            rows.append([r["challan_no"], r["po"], l["challan_item"], l["po_product"], l["pending"],
                         l["delivered"], l["difference"], l["status"], l["matched_by"]])
    sheet(ws2, [("Challan", 15), ("PO", 9), ("Challan item", 40), ("PO product", 38),
                ("Pending", 9), ("Delivered", 10), ("Difference", 11), ("Status", 15),
                ("Matched by", 18)], rows, 7)

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)
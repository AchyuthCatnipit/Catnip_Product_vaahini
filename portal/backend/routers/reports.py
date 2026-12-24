"""Reports: AI savings, spend, supplier performance, automation summary + Excel / PDF download."""
import io
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..config import ROOT
from ..security import get_current_user
from ..services.odoo_data import odoo

from fastapi import Depends
from ..permissions import allow

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(allow("reports.view"))])
FMT = "%Y-%m-%d %H:%M:%S"
IST = timedelta(hours=5, minutes=30)
REQ_RE = re.compile(r"PR-[\w-]+")
QUOTE_NOTE = "Quotation extracted by AI"


def _n(v):
    return v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else ""


def _ist(text):
    return datetime.strptime(text[:19], FMT) + IST


def _period(date_from, date_to):
    today = (datetime.utcnow() + IST).date()
    try:
        d1 = date.fromisoformat(date_from) if date_from else today.replace(day=1)
        d2 = date.fromisoformat(date_to) if date_to else today
    except ValueError:
        raise HTTPException(400, "Dates must be YYYY-MM-DD")
    if d2 < d1:
        raise HTTPException(400, "'To' date is before 'From' date")
    if (d2 - d1).days > 366:
        raise HTTPException(400, "Choose a period of one year or less")
    start = (datetime.combine(d1, datetime.min.time()) - IST).strftime(FMT)
    end = (datetime.combine(d2 + timedelta(days=1), datetime.min.time()) - IST).strftime(FMT)
    return d1, d2, start, end


def _jsonl(path, d1, d2, key):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
            if d1.isoformat() <= str(e.get(key, ""))[:10] <= d2.isoformat():
                out.append(e)
        except ValueError:
            continue
    return out


def build(date_from=None, date_to=None):
    d1, d2, start, end = _period(date_from, date_to)
    o = odoo()

    # ---------- Confirmed purchase orders in the period ----------
    pos = o.search_read("purchase.order", [["state", "in", ["purchase", "done"]],
                                           ["date_approve", ">=", start], ["date_approve", "<", end]],
                        ["name", "partner_id", "amount_untaxed", "amount_total", "date_approve", "create_date",
                         "origin", "order_line"], order="date_approve")
    po_by_id = {p["id"]: p for p in pos}
    line_ids = [i for p in pos for i in p["order_line"]]
    lines = o.read("purchase.order.line", line_ids,
                   ["order_id", "product_id", "product_qty", "price_unit", "price_subtotal"]) if line_ids else []

    # ---------- Spend ----------
    vend = defaultdict(lambda: {"spend": 0.0, "pos": 0})
    for p in pos:
        vend[_n(p["partner_id"])]["spend"] += p["amount_total"]
        vend[_n(p["partner_id"])]["pos"] += 1
    prod = defaultdict(lambda: {"spend": 0.0, "qty": 0.0})
    for l in lines:
        prod[_n(l["product_id"])]["spend"] += l["price_subtotal"]
        prod[_n(l["product_id"])]["qty"] += l["product_qty"]
    month = defaultdict(float)
    for p in pos:
        month[_ist(p["date_approve"]).strftime("%Y-%m")] += p["amount_total"]

    # ---------- AI savings (chosen quote vs the other quotes for the same request + product) ----------
    uc1 = [p for p in pos if (p.get("origin") or "").startswith("UC1")]
    reqs = sorted({r for p in uc1 for r in REQ_RE.findall(p["origin"])})
    rivals = []
    if reqs:
        domain = [["state", "=", "cancel"]] + ["|"] * (len(reqs) - 1) + [["origin", "ilike", r] for r in reqs]
        rivals = o.search_read("purchase.order", domain, ["name", "partner_id", "origin", "order_line"])
    check_ids = [p["id"] for p in uc1] + [r["id"] for r in rivals]
    quoted = {m["res_id"] for m in o.search_read(
        "mail.message", [["model", "=", "purchase.order"], ["res_id", "in", check_ids], ["body", "ilike", QUOTE_NOTE]],
        ["res_id"])} if check_ids else set()
    rivals = {r["id"]: r for r in rivals if r["id"] in quoted}
    rl_ids = [i for r in rivals.values() for i in r["order_line"]]
    rlines = o.read("purchase.order.line", rl_ids, ["order_id", "product_id", "price_unit"]) if rl_ids else []

    savings = []
    for l in lines:
        p = po_by_id[l["order_id"][0]]
        if p["id"] not in quoted or not (p.get("origin") or "").startswith("UC1"):
            continue
        preqs = set(REQ_RE.findall(p["origin"]))
        others = [(_n(rivals[x["order_id"][0]]["partner_id"]), x["price_unit"]) for x in rlines
                  if x["product_id"][0] == l["product_id"][0]
                  and preqs & set(REQ_RE.findall(rivals[x["order_id"][0]]["origin"]))]
        if not others:
            continue
        chosen, qty = l["price_unit"], l["product_qty"]
        all_prices = [chosen] + [pr for _, pr in others]
        savings.append({
            "id": l["id"], "po": p["name"], "po_id": p["id"], "vendor": _n(p["partner_id"]),
            "product": _n(l["product_id"]), "qty": qty, "chosen": chosen,
            "others": ", ".join(f"{v} Rs {pr:,.2f}" for v, pr in others),
            "highest": max(all_prices), "average": round(sum(all_prices) / len(all_prices), 2),
            "saved_vs_highest": round((max(all_prices) - chosen) * qty, 2),
            "saved_vs_average": round((sum(all_prices) / len(all_prices) - chosen) * qty, 2),
            "lowest": chosen <= min(pr for _, pr in others),
        })

    # ---------- Supplier delivery performance ----------
    picks = o.search_read("stock.picking", [["picking_type_code", "=", "incoming"], ["state", "=", "done"],
                                            ["date_done", ">=", start], ["date_done", "<", end]],
                          ["partner_id", "date_done", "scheduled_date", "date_deadline"])
    sup = defaultdict(lambda: {"receipts": 0, "on_time": 0, "late_days": 0.0, "late_open": 0})
    for k in picks:
        due = k.get("date_deadline") or k.get("scheduled_date")
        s = sup[_n(k["partner_id"])]
        s["receipts"] += 1
        late = (_ist(k["date_done"]).date() - _ist(due).date()).days if due else 0
        if late <= 0:
            s["on_time"] += 1
        else:
            s["late_days"] += late
    now = datetime.utcnow().strftime(FMT)
    for p in o.search_read("purchase.order", [["state", "=", "purchase"], ["receipt_status", "!=", "full"],
                                              ["date_planned", "<", now]], ["partner_id"]):
        sup[_n(p["partner_id"])]["late_open"] += 1
    suppliers = []
    for name, s in sorted(sup.items()):
        late_n = s["receipts"] - s["on_time"]
        suppliers.append({"id": name, "vendor": name, "receipts": s["receipts"],
                          "on_time_pct": round(100 * s["on_time"] / s["receipts"]) if s["receipts"] else None,
                          "avg_late_days": round(s["late_days"] / late_n, 1) if late_n else 0,
                          "late_open": s["late_open"]})

    # ---------- Automation ----------
    runs = _jsonl(ROOT / "logs" / "trigger_runs.jsonl", d1, d2, "started")
    req_batches = _jsonl(ROOT / "logs" / "purchase_requests.jsonl", d1, d2, "at")
    uploads = _jsonl(ROOT / "logs" / "challan_uploads.jsonl", d1, d2, "at")
    rfqs = o.search_count("purchase.order", [["origin", "ilike", "UC"], ["create_date", ">=", start], ["create_date", "<", end]]) \
        if hasattr(o, "search_count") else o.call("purchase.order", "search_count",
                                                   [["origin", "ilike", "UC"], ["create_date", ">=", start], ["create_date", "<", end]])
    quotes_read = o.call("mail.message", "search_count", [["model", "=", "purchase.order"], ["body", "ilike", QUOTE_NOTE],
                                                          ["date", ">=", start], ["date", "<", end]])
    hours = [(_ist(p["date_approve"]) - _ist(p["create_date"])).total_seconds() / 3600 for p in uc1]
    automation = {
        "requests_submitted": sum(b.get("submitted", 0) for b in req_batches), "request_batches": len(req_batches),
        "rfqs_created": rfqs, "quotes_read_by_ai": quotes_read, "pos_confirmed": len(pos),
        "challans_uploaded": len(uploads), "receipts_done": len(picks),
        "bot_runs_done": sum(1 for r in runs if r.get("result") in ("ok", "done")),
        "bot_runs_failed": sum(1 for r in runs if r.get("result") == "failed"),
        "avg_hours_rfq_to_po": round(sum(hours) / len(hours), 1) if hours else None,
    }

    spend = sum(p["amount_total"] for p in pos)
    saved_hi = round(sum(s["saved_vs_highest"] for s in savings), 2)
    compared_spend = sum(s["chosen"] * s["qty"] for s in savings)
    return {
        "period": {"from": d1.isoformat(), "to": d2.isoformat()},
        "summary": {"spend": round(spend, 2), "pos": len(pos), "vendors": len(vend),
                    "saved_vs_highest": saved_hi,
                    "saved_vs_average": round(sum(s["saved_vs_average"] for s in savings), 2),
                    "saved_pct": round(100 * saved_hi / (compared_spend + saved_hi), 1) if compared_spend + saved_hi else 0,
                    "lines_compared": len(savings), "lowest_chosen": sum(1 for s in savings if s["lowest"])},
        "savings": savings,
        "by_vendor": sorted([{"id": k, "vendor": k, **{x: round(y, 2) for x, y in v.items()}} for k, v in vend.items()],
                            key=lambda x: -x["spend"]),
        "by_product": sorted([{"id": k, "product": k, "spend": round(v["spend"], 2), "qty": v["qty"]} for k, v in prod.items()],
                             key=lambda x: -x["spend"]),
        "by_month": [{"month": k, "spend": round(v, 2)} for k, v in sorted(month.items())],
        "suppliers": suppliers,
        "automation": automation,
    }


@router.get("")
def report(date_from: str | None = None, date_to: str | None = None, user=Depends(get_current_user)):
    return build(date_from, date_to)


# ---------------- Excel ----------------
@router.get("/excel")
def excel(date_from: str | None = None, date_to: str | None = None, user=Depends(get_current_user)):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    r = build(date_from, date_to)
    wb = Workbook()
    head = Font(name="Arial", bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="2E7D32")
    money = '#,##0.00'

    def sheet(ws, title, headers, rows, widths, money_cols=()):
        ws.title = title
        ws.append(headers)
        for c in ws[1]:
            c.font, c.fill = head, fill
        for row in rows:
            ws.append(row)
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        for col in money_cols:
            for c in ws[col][1:]:
                c.number_format = money
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = Font(name="Arial")
        ws.freeze_panes = "A2"

    s, a = r["summary"], r["automation"]
    ws = wb.active
    sheet(ws, "Summary", ["Item", "Value"], [
        ["Period", f"{r['period']['from']} to {r['period']['to']}"],
        ["Total spend incl. GST (Rs)", s["spend"]], ["Purchase orders confirmed", s["pos"]], ["Vendors used", s["vendors"]],
        ["AI savings vs highest quote (Rs, excl. GST)", s["saved_vs_highest"]],
        ["AI savings vs average quote (Rs, excl. GST)", s["saved_vs_average"]],
        ["Savings % vs highest quote", s["saved_pct"] / 100],
        ["Lines compared by AI", s["lines_compared"]], ["Lowest price chosen", s["lowest_chosen"]],
        ["Purchase requests submitted", a["requests_submitted"]], ["RFQs created by bots", a["rfqs_created"]],
        ["Quotations read by AI", a["quotes_read_by_ai"]], ["Challans uploaded in portal", a["challans_uploaded"]],
        ["Goods receipts done", a["receipts_done"]], ["Bot runs done / failed", f"{a['bot_runs_done']} / {a['bot_runs_failed']}"],
        ["Average hours RFQ to PO", a["avg_hours_rfq_to_po"]],
        ["Generated", datetime.now().strftime("%d-%m-%Y %H:%M")],
    ], [44, 28])
    for c in ws["B"][1:]:
        c.number_format = money
    ws["B8"].number_format = "0.0%"
    for ref in ("B4", "B5", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B17"):
        ws[ref].number_format = "General"

    sheet(wb.create_sheet(), "AI Savings",
          ["PO", "Vendor chosen", "Product", "Qty", "Chosen price", "Other quotes", "Highest", "Average",
           "Saved vs highest", "Saved vs average", "Lowest price?"],
          [[x["po"], x["vendor"], x["product"], x["qty"], x["chosen"], x["others"], x["highest"], x["average"],
            x["saved_vs_highest"], x["saved_vs_average"], "Yes" if x["lowest"] else "No (other reasons)"] for x in r["savings"]],
          [10, 26, 34, 8, 13, 48, 12, 12, 16, 16, 18], money_cols=("E", "G", "H", "I", "J"))
    sheet(wb.create_sheet(), "Spend by Vendor", ["Vendor", "POs", "Spend incl. GST"],
          [[x["vendor"], x["pos"], x["spend"]] for x in r["by_vendor"]], [32, 8, 18], money_cols=("C",))
    sheet(wb.create_sheet(), "Spend by Product", ["Product", "Quantity", "Spend excl. GST"],
          [[x["product"], x["qty"], x["spend"]] for x in r["by_product"]], [40, 12, 18], money_cols=("C",))
    sheet(wb.create_sheet(), "Spend by Month", ["Month", "Spend incl. GST"],
          [[x["month"], x["spend"]] for x in r["by_month"]], [12, 18], money_cols=("B",))
    sheet(wb.create_sheet(), "Suppliers", ["Vendor", "Receipts", "On-time %", "Avg days late", "Late open POs"],
          [[x["vendor"], x["receipts"], (x["on_time_pct"] / 100) if x["on_time_pct"] is not None else None,
            x["avg_late_days"], x["late_open"]] for x in r["suppliers"]], [32, 10, 12, 14, 14])
    for c in wb["Suppliers"]["C"][1:]:
        c.number_format = "0%"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    name = f"VAAHINI-report-{r['period']['from']}-to-{r['period']['to']}.xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---------------- PDF ----------------
@router.get("/pdf")
def pdf(date_from: str | None = None, date_to: str | None = None, user=Depends(get_current_user)):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    r = build(date_from, date_to)
    s, a = r["summary"], r["automation"]
    st = getSampleStyleSheet()
    rs = lambda v: f"Rs {v:,.2f}"  # noqa: E731  (default PDF fonts have no Rupee sign)
    green = colors.HexColor("#2E7D32")

    def table(headers, rows, widths):
        t = Table([headers] + rows, colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), green), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BDBDBD")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F8E9")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return t

    para = lambda t: Paragraph(t, st["BodyText"])  # noqa: E731
    story = [
        Paragraph("VAAHINI - Procurement & Inventory Report", st["Title"]),
        para(f"Period: <b>{r['period']['from']}</b> to <b>{r['period']['to']}</b> · Generated {datetime.now():%d-%m-%Y %H:%M}"),
        Spacer(1, 6 * mm),
        Paragraph("Summary", st["Heading2"]),
        table(["Total spend (incl. GST)", "POs", "Vendors", "AI saved vs highest", "AI saved vs average", "Lowest price chosen"],
              [[rs(s["spend"]), s["pos"], s["vendors"], f"{rs(s['saved_vs_highest'])} ({s['saved_pct']}%)",
                rs(s["saved_vs_average"]), f"{s['lowest_chosen']} of {s['lines_compared']}"]],
              [45, 18, 20, 55, 45, 40]),
        Spacer(1, 5 * mm),
        Paragraph("AI Supplier Selection - Savings (excl. GST)", st["Heading2"]),
        table(["PO", "Vendor", "Product", "Qty", "Chosen", "Other quotes", "Saved vs highest", "Lowest?"],
              [[x["po"], para(x["vendor"]), para(x["product"]), f"{x['qty']:g}", rs(x["chosen"]), para(x["others"]),
                rs(x["saved_vs_highest"]), "Yes" if x["lowest"] else "No"] for x in r["savings"][:40]]
              or [["-", "No AI comparisons in this period", "", "", "", "", "", ""]],
              [18, 38, 50, 14, 24, 70, 30, 16]),
        Spacer(1, 5 * mm),
        Paragraph("Spend by Vendor (incl. GST)", st["Heading2"]),
        table(["Vendor", "POs", "Spend"], [[x["vendor"], x["pos"], rs(x["spend"])] for x in r["by_vendor"]] or [["-", "", ""]],
              [90, 20, 45]),
        Spacer(1, 5 * mm),
        Paragraph("Top 10 Products by Spend (excl. GST)", st["Heading2"]),
        table(["Product", "Quantity", "Spend"], [[x["product"], f"{x['qty']:g}", rs(x["spend"])] for x in r["by_product"][:10]]
              or [["-", "", ""]], [110, 25, 45]),
        Spacer(1, 5 * mm),
        Paragraph("Supplier Delivery Performance", st["Heading2"]),
        table(["Vendor", "Receipts", "On time", "Avg days late", "Late open POs"],
              [[x["vendor"], x["receipts"], f"{x['on_time_pct']}%" if x["on_time_pct"] is not None else "-",
                x["avg_late_days"], x["late_open"]] for x in r["suppliers"]] or [["-", "", "", "", ""]],
              [90, 25, 25, 30, 30]),
        Spacer(1, 5 * mm),
        Paragraph("Automation", st["Heading2"]),
        table(["Requests", "RFQs by bots", "Quotes read by AI", "POs confirmed", "Challans uploaded", "Receipts",
               "Bot runs done / failed", "Avg hours RFQ to PO"],
              [[a["requests_submitted"], a["rfqs_created"], a["quotes_read_by_ai"], a["pos_confirmed"], a["challans_uploaded"],
                a["receipts_done"], f"{a['bot_runs_done']} / {a['bot_runs_failed']}", a["avg_hours_rfq_to_po"] or "-"]],
              [28, 28, 32, 30, 32, 24, 40, 36]),
    ]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                      topMargin=12 * mm, bottomMargin=12 * mm, title="VAAHINI Report").build(story)
    buf.seek(0)
    name = f"VAAHINI-report-{r['period']['from']}-to-{r['period']['to']}.pdf"
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})
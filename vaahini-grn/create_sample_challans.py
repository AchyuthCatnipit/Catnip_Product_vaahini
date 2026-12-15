"""Creates delivery challans for the POs confirmed by the latest UC1 run.

- Mysore    : packing list without codes, SHORT (480 of 500 boxes)       -> email
- Pune      : EXCESS cable (22 of 20) + WRONG PRODUCT (LED 40W)          -> email
- Sri Lakshmi: exact match, scanned image                                -> drop folder
- Mysore    : same challan emailed again                                 -> DUPLICATE
"""
import json
import shutil
import smtplib
import sys
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from shared.odoo_client import OdooClient  # noqa: E402

SAMPLES = HERE / "input" / "sample_challans"
DROP = HERE / "input" / "drop"
SMTP_HOST, SMTP_PORT = "localhost", 1025
BOT_EMAIL = "bot@vaahini.local"
SHIP_TO = "VAAHINI Pvt Ltd, VAAHINI Bengaluru Warehouse, MG Road, Bengaluru 560001, Karnataka"
TODAY = datetime.now().strftime("%d-%m-%Y")
STAMP = datetime.now().strftime("%m%d%H%M")

VENDORS = {
    "Mysore Packaging Co": {"address": "8 Hebbal Industrial Area, Mysuru 570016, Karnataka",
                            "gstin": "29FGHIJ5678K1Z2", "email": "sales@mysorepack.test"},
    "Pune Electricals Pvt Ltd": {"address": "7 Bhosari MIDC, Pune 411026, Maharashtra",
                                 "gstin": "27KLMNO9012P1Z8", "email": "orders@puneelec.test"},
    "Sri Lakshmi Traders": {"address": "12 KR Market Road, Bengaluru 560002, Karnataka",
                            "gstin": "29WXYZA7890B1Z1", "email": "sales@srilakshmi.test"},
}


def find_pos():
    """Latest confirmed UC1 PO per vendor that is still waiting for goods."""
    odoo = OdooClient()
    pos = odoo.search_read("purchase.order",
                           [["origin", "=like", "UC1 %"], ["state", "=", "purchase"],
                            ["receipt_status", "in", ["pending", "partial"]]],
                           ["name", "partner_id"], order="id desc")
    latest = {}
    for p in pos:
        latest.setdefault(p["partner_id"][1], p["name"])
    missing = [v for v in VENDORS if v not in latest]
    if missing:
        raise SystemExit(f"No open UC1 PO for {missing} - run Use Case 1 (and approve) first.")
    return latest


def _safe(no):
    return no.replace("/", "-")


def make_pdf(c, path):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm)
    story = [Paragraph(f"<b>{c['vendor']}</b>", styles["Title"]),
             Paragraph(f"{c['address']}<br/>GSTIN: {c['gstin']} | Email: {c['email']}", styles["Normal"]),
             Spacer(1, 6 * mm), Paragraph(f"<b>{c['title']}</b>", styles["Heading2"]),
             Paragraph(f"Challan No: <b>{c['no']}</b> &nbsp;&nbsp; Date: {TODAY}<br/>"
                       f"Your PO Ref: <b>{c['po']}</b><br/>Ship To: {SHIP_TO}", styles["Normal"]),
             Spacer(1, 6 * mm)]
    header = ["S.No", "Item Code", "Description", "Qty", "Unit"] if c["codes"] else \
             ["S.No", "Description of Goods", "Quantity", "UOM"]
    rows = [header] + [([i, code, d, q, u] if c["codes"] else [i, d, q, u])
                       for i, (code, d, q, u) in enumerate(c["items"], 1)]
    table = Table(rows, hAlign="LEFT")
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    story += [table, Spacer(1, 15 * mm),
              Paragraph(f"Received by: ____________ &nbsp;&nbsp; For {c['vendor']}: ____________ "
                        "(Authorised Signatory)", styles["Normal"])]
    doc.build(story)


def make_scanned_image(c, path):
    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    try:
        big, normal = ImageFont.truetype("arial.ttf", 44), ImageFont.truetype("arial.ttf", 28)
    except OSError:
        big, normal = ImageFont.load_default(size=44), ImageFont.load_default(size=28)
    y = 80
    draw.text((80, y), c["vendor"].upper(), fill="black", font=big)
    y += 70
    for line in [c["address"], f"GSTIN: {c['gstin']}", "", c["title"],
                 f"Challan No: {c['no']}        Date: {TODAY}", f"Ref your PO No: {c['po']}",
                 f"To: {SHIP_TO}", ""]:
        draw.text((80, y), line, fill="black", font=normal)
        y += 45
    draw.line((80, y, 1160, y), fill="black", width=2)
    y += 20
    draw.text((80, y), "Sl   Particulars                                   Qty        Unit",
              fill="black", font=normal)
    y += 45
    for i, (_, d, q, u) in enumerate(c["items"], 1):
        draw.text((80, y), f"{i}    {d}", fill="black", font=normal)
        draw.text((820, y), str(q), fill="black", font=normal)
        draw.text((960, y), u, fill="black", font=normal)
        y += 45
    draw.line((80, y, 1160, y), fill="black", width=2)
    img.rotate(1.2, expand=True, fillcolor="white").convert("L").save(path)


def send_email(c, pdf_path, resend=False):
    msg = EmailMessage()
    msg["From"] = f"{c['vendor']} <{c['email']}>"
    msg["To"] = BOT_EMAIL
    msg["Subject"] = f"Delivery Challan {c['no']} - PO {c['po']}" + (" (resend)" if resend else "")
    msg.set_content(f"Dear Sir/Madam,\n\nPlease find attached delivery challan {c['no']} "
                    f"against your PO {c['po']}.\n\nRegards,\n{c['vendor']}")
    msg.add_attachment(pdf_path.read_bytes(), maintype="application", subtype="pdf",
                       filename=pdf_path.name)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.send_message(msg)


def main():
    SAMPLES.mkdir(parents=True, exist_ok=True)
    DROP.mkdir(parents=True, exist_ok=True)
    pos = find_pos()
    challans = [
        {"vendor": "Mysore Packaging Co", "no": f"MPC/{STAMP}", "title": "PACKING LIST", "codes": False,
         "send": "email", "items": [(None, "Carton box 18x12x12 (corrugated, 5 ply)", 480, "Nos"),
                                    (None, "Nitrile gloves - pair", 200, "Pairs")]},
        {"vendor": "Pune Electricals Pvt Ltd", "no": f"PEL-DC-{STAMP}", "title": "DELIVERY CHALLAN",
         "codes": True, "send": "email", "items": [("P008", "Industrial Cable 2.5 sq mm 90m", 22, "Coils"),
                                                   ("LED-40W", "LED Tube Light 40W", 10, "Nos")]},
        {"vendor": "Sri Lakshmi Traders", "no": f"SLT-DC-{STAMP}", "title": "DELIVERY CHALLAN",
         "codes": False, "send": "drop_image",
         "items": [(None, "A4 Copier Paper 500 sheets (reams)", 100, "Reams")]},
    ]
    expected = {}
    for c in challans:
        c.update(VENDORS[c["vendor"]], po=pos[c["vendor"]])
        expected[c["no"]] = {"po": c["po"], "qtys": sorted(float(i[2]) for i in c["items"])}
        if c["send"] == "email":
            pdf = SAMPLES / f"{_safe(c['no'])}.pdf"
            make_pdf(c, pdf)
            send_email(c, pdf)
            print(f"Emailed  {c['no']:<17} PO {c['po']}  ({c['vendor']})")
        else:
            png = SAMPLES / f"{_safe(c['no'])}_scan.png"
            make_scanned_image(c, png)
            shutil.copy(png, DROP / png.name)
            print(f"Dropped  {c['no']:<17} PO {c['po']}  ({c['vendor']}) -> input\\drop\\{png.name}")

    send_email(challans[0], SAMPLES / f"{_safe(challans[0]['no'])}.pdf", resend=True)
    print(f"Emailed  {challans[0]['no']:<17} PO {challans[0]['po']}  (DUPLICATE resend)")
    (SAMPLES / "expected.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
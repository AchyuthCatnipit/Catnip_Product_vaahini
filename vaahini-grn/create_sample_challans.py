"""Creates sample delivery challans (PDF + one scanned image) for testing Use Case 2.

- 4 PDF challans + 1 duplicate are emailed to the bot (Mailpit)
- 1 'scanned' PNG challan is dropped in the warehouse drop folder
"""
import shutil
import smtplib
from email.message import EmailMessage
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "input" / "sample_challans"
DROP = HERE / "input" / "drop"
SMTP_HOST, SMTP_PORT = "localhost", 1025
BOT_EMAIL = "bot@vaahini.local"
SHIP_TO = "VAAHINI Pvt Ltd, VAAHINI Bengaluru Warehouse, MG Road, Bengaluru 560001, Karnataka"

CHALLANS = [
    {"no": "KIS-DC-1045", "vendor": "Karnataka Industrial Supplies",
     "address": "45 Peenya Phase 2, Bengaluru 560058, Karnataka", "gstin": "29ABCDE1234F1Z5",
     "email": "orders@kisupplies.test", "po": "P00015", "date": "09-12-2026",
     "title": "DELIVERY CHALLAN", "codes": True, "send": "email",
     "items": [("P002", "Corrugated Carton Box 18x12x12", 500, "Nos"),
               ("P007", "Stretch Wrap Film Roll", 50, "Rolls")]},
    {"no": "MPC/2026/887", "vendor": "Mysore Packaging Co",
     "address": "8 Hebbal Industrial Area, Mysuru 570016, Karnataka", "gstin": "29FGHIJ5678K1Z2",
     "email": "sales@mysorepack.test", "po": "P00020", "date": "09-12-2026",
     "title": "PACKING LIST", "codes": False, "send": "email",
     "items": [(None, "Carton box 18x12x12 (corrugated, 5 ply)", 480, "Nos"),
               (None, "Nitrile gloves - pair", 200, "Pairs")]},
    {"no": "PEL-DC-3321", "vendor": "Pune Electricals Pvt Ltd",
     "address": "7 Bhosari MIDC, Pune 411026, Maharashtra", "gstin": "27KLMNO9012P1Z8",
     "email": "orders@puneelec.test", "po": "P00016", "date": "08-12-2026",
     "title": "DELIVERY CHALLAN", "codes": True, "send": "email",
     "items": [("P006", "LED Tube Light 20W", 65, "Nos"),
               ("P008", "Industrial Cable 2.5 sq mm 90m", 20, "Coils")]},
    {"no": "CSF-DC-0912", "vendor": "Chennai Steel & Fasteners",
     "address": "21 Ambattur Industrial Estate, Chennai 600058, Tamil Nadu", "gstin": "33QRSTU3456V1Z4",
     "email": "sales@chennaisteel.test", "po": "P00019", "date": "08-12-2026",
     "title": "DELIVERY CHALLAN", "codes": True, "send": "email",
     "items": [("P004", "Hex Bolt M10x50 SS", 800, "Nos"),
               ("HB-M12", "Hex Bolt M12x60 SS", 100, "Nos")]},
    {"no": "SLT-DC-221", "vendor": "Sri Lakshmi Traders",
     "address": "12 KR Market Road, Bengaluru 560002, Karnataka", "gstin": "29WXYZA7890B1Z1",
     "email": "sales@srilakshmi.test", "po": "P00022", "date": "09-12-2026",
     "title": "DELIVERY CHALLAN", "codes": False, "send": "drop_image",
     "items": [(None, "A4 Copier Paper 500 sheets (reams)", 100, "Reams")]},
]


def _safe(no):
    return no.replace("/", "-")


def make_pdf(c, path):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm)
    story = [
        Paragraph(f"<b>{c['vendor']}</b>", styles["Title"]),
        Paragraph(f"{c['address']}<br/>GSTIN: {c['gstin']} | Email: {c['email']}", styles["Normal"]),
        Spacer(1, 6 * mm),
        Paragraph(f"<b>{c['title']}</b>", styles["Heading2"]),
        Paragraph(f"Challan No: <b>{c['no']}</b> &nbsp;&nbsp; Date: {c['date']}<br/>"
                  f"Your PO Ref: <b>{c['po']}</b><br/>Ship To: {SHIP_TO}", styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    header = ["S.No", "Item Code", "Description", "Qty", "Unit"] if c["codes"] else \
             ["S.No", "Description of Goods", "Quantity", "UOM"]
    rows = [header]
    for i, (code, desc, qty, unit) in enumerate(c["items"], 1):
        rows.append([i, code, desc, qty, unit] if c["codes"] else [i, desc, qty, unit])
    table = Table(rows, hAlign="LEFT")
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    story += [table, Spacer(1, 10 * mm),
              Paragraph("Goods sent on returnable basis: No. Vehicle No: KA-01-AB-1234", styles["Normal"]),
              Spacer(1, 15 * mm),
              Paragraph("Received by: ____________________ &nbsp;&nbsp;&nbsp; "
                        f"For {c['vendor']}: ____________________ (Authorised Signatory)",
                        styles["Normal"])]
    doc.build(story)


def make_scanned_image(c, path):
    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    try:
        big, normal = ImageFont.truetype("arial.ttf", 44), ImageFont.truetype("arial.ttf", 28)
    except OSError:
        big, normal = ImageFont.load_default(size=44), ImageFont.load_default(size=28)
    y = 80
    draw.text((80, y), c["vendor"].upper(), fill="black", font=big); y += 70
    for line in [c["address"], f"GSTIN: {c['gstin']}", "", c["title"],
                 f"Challan No: {c['no']}        Date: {c['date']}",
                 f"Ref your PO No: {c['po']}", f"To: {SHIP_TO}", ""]:
        draw.text((80, y), line, fill="black", font=normal); y += 45
    draw.line((80, y, 1160, y), fill="black", width=2); y += 20
    draw.text((80, y), "Sl   Particulars                                   Qty        Unit",
              fill="black", font=normal); y += 45
    draw.line((80, y, 1160, y), fill="black", width=2); y += 20
    for i, (_, desc, qty, unit) in enumerate(c["items"], 1):
        draw.text((80, y), f"{i}    {desc}", fill="black", font=normal)
        draw.text((820, y), str(qty), fill="black", font=normal)
        draw.text((960, y), unit, fill="black", font=normal); y += 45
    draw.line((80, y, 1160, y), fill="black", width=2); y += 120
    draw.text((80, y), "Receiver's Signature            For Sri Lakshmi Traders", fill="black", font=normal)
    img = img.rotate(1.2, expand=True, fillcolor="white").convert("L")   # slightly tilted, greyscale "scan"
    img.save(path)


def send_email(c, pdf_path, resend=False):
    msg = EmailMessage()
    msg["From"] = f"{c['vendor']} <{c['email']}>"
    msg["To"] = BOT_EMAIL
    msg["Subject"] = f"Delivery Challan {c['no']} - PO {c['po']}" + (" (resend)" if resend else "")
    msg.set_content(f"Dear Sir/Madam,\n\nPlease find attached the delivery challan {c['no']} "
                    f"against your PO {c['po']}. Goods dispatched today.\n\nRegards,\n{c['vendor']}")
    msg.add_attachment(pdf_path.read_bytes(), maintype="application", subtype="pdf",
                       filename=pdf_path.name)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.send_message(msg)


def main():
    SAMPLES.mkdir(parents=True, exist_ok=True)
    DROP.mkdir(parents=True, exist_ok=True)
    for c in CHALLANS:
        if c["send"] == "email":
            pdf = SAMPLES / f"{_safe(c['no'])}.pdf"
            make_pdf(c, pdf)
            send_email(c, pdf)
            print(f"Emailed  {c['no']:<13} PO {c['po']}  ({c['vendor']})")
        else:
            png = SAMPLES / f"{_safe(c['no'])}_scan.png"
            make_scanned_image(c, png)
            shutil.copy(png, DROP / png.name)
            print(f"Dropped  {c['no']:<13} PO {c['po']}  ({c['vendor']}) -> input\\drop\\{png.name}")

    # duplicate: Karnataka Industrial resends the same challan
    first = CHALLANS[0]
    send_email(first, SAMPLES / f"{_safe(first['no'])}.pdf", resend=True)
    print(f"Emailed  {first['no']:<13} PO {first['po']}  (DUPLICATE resend)")


if __name__ == "__main__":
    main()
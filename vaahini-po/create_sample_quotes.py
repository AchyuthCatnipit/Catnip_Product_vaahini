"""Sends supplier quotation replies into Mailpit for the CURRENT sent UC1 RFQs (looked up in Odoo)."""
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.odoo_client import OdooClient  # noqa: E402

SMTP_HOST, SMTP_PORT = "localhost", 1025
BOT_EMAIL = "bot@vaahini.local"

TEMPLATES = {
    "Mysore Packaging Co": ("sales@mysorepack.test", """Dear VAAHINI Purchase Team,

Thank you for your RFQ {rfq}. Please find our quotation below:

1. Corrugated Carton Box 18x12x12  - Qty 500  - Rs 29.50 per box
2. Nitrile Safety Gloves (pair)     - Qty 200  - Rs 57.00 per pair

Prices are exclusive of GST.
Delivery: 5 days from PO date.
Quotation valid for 15 days.

Regards,
Manjunath H
Mysore Packaging Co"""),
    "Karnataka Industrial Supplies": ("orders@kisupplies.test", """Hello,

Regarding your request {rfq} - we are happy to offer the carton boxes at thirty-one
rupees each, and the A4 copier paper at Rs 250 per ream. Both items are in stock and we
can deliver within 3 working days. GST extra as applicable.

Thanks & regards,
Prakash
Karnataka Industrial Supplies, Peenya"""),
    "Sri Lakshmi Traders": ("sales@srilakshmi.test", """Sir,

Ref {rfq}
A4 paper 500 sheets - 100 nos @ 238/- + GST
Dispatch in 2 days.

Sri Lakshmi Traders"""),
    "Pune Electricals Pvt Ltd": ("orders@puneelec.test", """Dear Sir/Madam,

With reference to RFQ {rfq}, our offer for Industrial Cable 2.5 sq mm (90 m coil),
quantity 20 coils:

Unit price: Rs 2,150 per coil
Special discount: 3% on the total order value
Delivery: 10 days, as copper stock is arriving next week
Freight: free delivery to Bengaluru
Taxes: IGST 18% extra

Best regards,
Sneha Kulkarni
Pune Electricals Pvt Ltd"""),
    "Chennai Steel & Fasteners": ("sales@chennaisteel.test", """Dear Team,

Thanks for RFQ {rfq}.

- Industrial Cable 2.5 sq mm 90m: Rs 2,120 per coil, delivery in 6 days.
- Nitrile Safety Gloves: currently OUT OF STOCK. We can supply in 3 weeks at Rs 54 per pair
  if that works for you.

GST extra.

Regards,
Karthik R
Chennai Steel & Fasteners"""),
}

odoo = OdooClient()
rfqs = odoo.search_read("purchase.order", [["origin", "=like", "UC1 %"], ["state", "=", "sent"]],
                        ["name", "partner_id"], order="id desc")
latest = {}
for r in rfqs:
    latest.setdefault(r["partner_id"][1], r["name"])
if not latest:
    raise SystemExit("No sent UC1 RFQs found - run steps 1-5 first.")

with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
    for vendor, rfq in sorted(latest.items(), key=lambda x: x[1]):
        if vendor not in TEMPLATES:
            continue
        sender, body = TEMPLATES[vendor]
        msg = EmailMessage()
        msg["From"] = f"{vendor} <{sender}>"
        msg["To"] = BOT_EMAIL
        msg["Subject"] = f"Re: VAAHINI Pvt Ltd Order (Ref {rfq})"
        msg.set_content(body.format(rfq=rfq))
        smtp.send_message(msg)
        print(f"Sent quotation reply for {rfq} from {vendor}")
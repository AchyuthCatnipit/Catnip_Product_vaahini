"""Sends 5 sample supplier quotation replies into Mailpit (testing Use Case 1, Step 6)."""
import smtplib
from email.message import EmailMessage

SMTP_HOST, SMTP_PORT = "localhost", 1025
BOT_EMAIL = "bot@vaahini.local"

QUOTES = [
    ("P00020", "Mysore Packaging Co", "sales@mysorepack.test",
     """Dear VAAHINI Purchase Team,

Thank you for your RFQ P00020. Please find our quotation below:

1. Corrugated Carton Box 18x12x12  - Qty 500  - Rs 29.50 per box
2. Nitrile Safety Gloves (pair)     - Qty 200  - Rs 57.00 per pair

Prices are exclusive of GST.
Delivery: 5 days from PO date.
Quotation valid for 15 days.

Regards,
Manjunath H
Mysore Packaging Co"""),

    ("P00021", "Karnataka Industrial Supplies", "orders@kisupplies.test",
     """Hello,

Regarding your request P00021 - we are happy to offer the carton boxes at thirty-one
rupees each, and the A4 copier paper at Rs 250 per ream. Both items are in stock and we
can deliver within 3 working days. GST extra as applicable.

Thanks & regards,
Prakash
Karnataka Industrial Supplies, Peenya"""),

    ("P00022", "Sri Lakshmi Traders", "sales@srilakshmi.test",
     """Sir,

Ref P00022
A4 paper 500 sheets - 100 nos @ 238/- + GST
Dispatch in 2 days.

Sri Lakshmi Traders"""),

    ("P00023", "Pune Electricals Pvt Ltd", "orders@puneelec.test",
     """Dear Sir/Madam,

With reference to RFQ P00023, our offer for Industrial Cable 2.5 sq mm (90 m coil),
quantity 20 coils:

Unit price: Rs 2,150 per coil
Special discount: 3% on the total order value
Delivery: 10 days, as copper stock is arriving next week
Freight: free delivery to Bengaluru
Taxes: IGST 18% extra

Best regards,
Sneha Kulkarni
Pune Electricals Pvt Ltd"""),

    ("P00024", "Chennai Steel & Fasteners", "sales@chennaisteel.test",
     """Dear Team,

Thanks for RFQ P00024.

- Industrial Cable 2.5 sq mm 90m: Rs 2,120 per coil, delivery in 6 days.
- Nitrile Safety Gloves: currently OUT OF STOCK. We can supply in 3 weeks at Rs 54 per pair
  if that works for you.

GST extra.

Regards,
Karthik R
Chennai Steel & Fasteners"""),
]

with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
    for rfq, vendor, sender, body in QUOTES:
        msg = EmailMessage()
        msg["From"] = f"{vendor} <{sender}>"
        msg["To"] = BOT_EMAIL
        msg["Subject"] = f"Re: VAAHINI Pvt Ltd Order (Ref {rfq})"
        msg.set_content(body)
        smtp.send_message(msg)
        print(f"Sent quotation reply for {rfq} from {vendor}")
import xmlrpc.client
from datetime import datetime, timedelta

URL, DB, USER, PASSWORD = "http://localhost:8069", "vaahini", "admin", "admin"
COMPANY_ID = 2
CTX = {"allowed_company_ids": [COMPANY_ID], "lang": "en_US"}

common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
uid = common.authenticate(DB, USER, PASSWORD, {})
models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object", allow_none=True)


def call(model, method, *args, ctx=None, **kw):
    kw["context"] = {**CTX, **(ctx or {})}
    return models.execute_kw(DB, uid, PASSWORD, model, method, list(args), kw)


def find_or_create(model, domain, values):
    ids = call(model, "search", domain, limit=1)
    if ids:
        return ids[0], False
    return call(model, "create", values), True


def when(days):
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d 10:00:00")


def call_action(model, method, ids):
    """Call a button/action method. Odoo returns None -> XML-RPC error, but the work is done."""
    try:
        return call(model, method, ids)
    except xmlrpc.client.Fault as e:
        if "cannot marshal None" in str(e):
            return None
        raise


# ---------- Lookups ----------
india = call("res.country", "search", [["code", "=", "IN"]], limit=1)[0]

def state(code):
    return call("res.country.state", "search",
                [["country_id", "=", india], ["code", "=", code]], limit=1)[0]

def tax(name):
    return call("account.tax", "search",
                [["company_id", "=", COMPANY_ID], ["name", "=", name]], limit=1)[0]

GST18_P, GST18_S = tax("18% GST P"), tax("18% GST S")

wh = call("stock.warehouse", "search_read", [["company_id", "=", COMPANY_ID]],
          fields=["id", "name", "lot_stock_id"], limit=1)[0]
STOCK_LOC = wh["lot_stock_id"][0]
call("stock.warehouse", "write", [wh["id"]], {"name": "VAAHINI Bengaluru Warehouse"})
print(f"Warehouse: VAAHINI Bengaluru Warehouse  (stock location id {STOCK_LOC})")


# ---------- 1. Vendors ----------
VENDORS = [
    ("Sri Lakshmi Traders",          "12 KR Market Road",   "Bengaluru", "KA", "560002", "sales@srilakshmi.test"),
    ("Karnataka Industrial Supplies", "45 Peenya Phase 2",  "Bengaluru", "KA", "560058", "orders@kisupplies.test"),
    ("Mysore Packaging Co",          "8 Hebbal Industrial", "Mysuru",    "KA", "570016", "sales@mysorepack.test"),
    ("Chennai Steel & Fasteners",    "21 Ambattur Estate",  "Chennai",   "TN", "600058", "sales@chennaisteel.test"),
    ("Pune Electricals Pvt Ltd",     "7 Bhosari MIDC",      "Pune",      "MH", "411026", "orders@puneelec.test"),
]

vendor_ids = []
print("\nVendors:")
for name, street, city, st, zip_, email in VENDORS:
    vid, new = find_or_create("res.partner", [["name", "=", name]], {
        "name": name, "is_company": True, "supplier_rank": 1,
        "street": street, "city": city, "zip": zip_,
        "state_id": state(st), "country_id": india,
        "email": email, "phone": "+91 80 4000 1000",
    })
    vendor_ids.append(vid)
    print(f"  {'created' if new else 'exists '}  {name} ({st})")


# ---------- 2. Products, vendor prices, stock, reorder rules ----------
# code, name, cost, min, max, opening qty, [(vendor index, price, lead days)]
PRODUCTS = [
    ("P001", "A4 Copier Paper (500 sheets)",    250, 50,  200,  30,   [(0, 240, 3), (1, 255, 2)]),
    ("P002", "Corrugated Carton Box 18x12x12",   35, 200, 1000, 500,  [(1, 32, 4),  (2, 30, 5)]),
    ("P003", "Packing Tape 2 inch",              45, 100, 400,  60,   [(0, 42, 2),  (2, 44, 3)]),
    ("P004", "Hex Bolt M10x50 SS",               12, 500, 2000, 1500, [(3, 11, 7),  (1, 12.5, 3)]),
    ("P005", "Nitrile Safety Gloves (pair)",     60, 100, 500,  80,   [(2, 58, 4),  (3, 55, 6)]),
    ("P006", "LED Tube Light 20W",              320, 40,  150,  100,  [(4, 300, 6), (1, 315, 3)]),
    ("P007", "Stretch Wrap Film Roll",          450, 30,  120,  45,   [(1, 430, 3), (2, 445, 4)]),
    ("P008", "Industrial Cable 2.5 sq mm 90m", 2200, 10,  40,   5,    [(4, 2100, 7), (3, 2180, 8)]),
]

product_ids, vendor_price = {}, {}
print("\nProducts:")
for code, name, cost, mn, mx, qty, sellers in PRODUCTS:
    tmpl_id, new = find_or_create("product.template", [["default_code", "=", code]], {
        "name": name, "default_code": code,
        "type": "consu", "is_storable": True,
        "purchase_ok": True, "sale_ok": True,
        "standard_price": cost, "list_price": round(cost * 1.3, 2),
        "supplier_taxes_id": [(6, 0, [GST18_P])], "taxes_id": [(6, 0, [GST18_S])],
        "company_id": COMPANY_ID,
    })
    pid = call("product.product", "search", [["product_tmpl_id", "=", tmpl_id]], limit=1)[0]
    product_ids[code] = pid

    # Vendor prices
    for vi, price, lead in sellers:
        vendor_price[(code, vi)] = price
        find_or_create("product.supplierinfo",
                       [["product_tmpl_id", "=", tmpl_id], ["partner_id", "=", vendor_ids[vi]]],
                       {"product_tmpl_id": tmpl_id, "partner_id": vendor_ids[vi],
                        "price": price, "min_qty": 1, "delay": lead,
                        "company_id": COMPANY_ID})

    # Opening stock (only if the product has no stock yet)
    on_hand = call("product.product", "read", [pid], fields=["qty_available"],
                   ctx={"location": STOCK_LOC})[0]["qty_available"]
    if on_hand == 0:
        qid = call("stock.quant", "create",
                   {"product_id": pid, "location_id": STOCK_LOC, "inventory_quantity": qty},
                   ctx={"inventory_mode": True})
        call_action("stock.quant", "action_apply_inventory", [qid])

    # Reordering rule (manual = bot decides, Odoo won't auto-create RFQs)
    find_or_create("stock.warehouse.orderpoint",
                   [["product_id", "=", pid], ["location_id", "=", STOCK_LOC]],
                   {"product_id": pid, "location_id": STOCK_LOC, "warehouse_id": wh["id"],
                    "product_min_qty": mn, "product_max_qty": mx,
                    "trigger": "manual", "company_id": COMPANY_ID})

    flag = "  <-- below minimum" if qty < mn else ""
    print(f"  {'created' if new else 'exists '}  {code} {name}  stock={qty} min={mn}{flag}")


# ---------- 3. Purchase orders ----------
# tag, vendor index, [(product code, qty)], action, delivery in N days (negative = late)
POS = [
    ("SEED-01", 0, [("P001", 100), ("P003", 150)], "draft",   7),
    ("SEED-02", 3, [("P004", 1000)],               "draft",  10),
    ("SEED-03", 1, [("P002", 500), ("P007", 50)],  "confirm", 3),
    ("SEED-04", 4, [("P006", 60), ("P008", 20)],   "confirm", 5),
    ("SEED-05", 2, [("P005", 200)],                "confirm", 2),
    ("SEED-06", 0, [("P001", 80)],                 "confirm", -4),
    ("SEED-07", 3, [("P004", 800), ("P005", 100)], "confirm", -2),
]

print("\nPurchase orders:")
for tag, vi, lines, action, days in POS:
    existing = call("purchase.order", "search_read", [["origin", "=", tag]],
                    fields=["name", "state"], limit=1)
    if existing:
        print(f"  exists   {existing[0]['name']} ({tag}) state={existing[0]['state']}")
        continue
    po_id = call("purchase.order", "create", {
        "partner_id": vendor_ids[vi], "company_id": COMPANY_ID, "origin": tag,
        "order_line": [(0, 0, {
            "product_id": product_ids[code], "product_qty": q,
            "price_unit": vendor_price[(code, vi)], "date_planned": when(days),
        }) for code, q in lines],
    })
    if action == "confirm":
        call("purchase.order", "button_confirm", [po_id])
    po = call("purchase.order", "read", [po_id], fields=["name", "state", "amount_total"])[0]
    late = "  <-- LATE" if days < 0 else ""
    print(f"  created  {po['name']} ({tag}) {VENDORS[vi][0]}  "
          f"state={po['state']}  total=Rs {po['amount_total']:,.2f}{late}")

print("\nDone.")
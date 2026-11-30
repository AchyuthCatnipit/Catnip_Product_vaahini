import xmlrpc.client

URL, DB, USER, PASSWORD = "http://localhost:8069", "vaahini", "admin", "admin"
COMPANY_ID = 2
CTX = {"allowed_company_ids": [COMPANY_ID], "active_test": False}

common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
uid = common.authenticate(DB, USER, PASSWORD, {})
models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object")

def call(model, method, *args, **kw):
    kw["context"] = CTX
    return models.execute_kw(DB, uid, PASSWORD, model, method, list(args), kw)

def tax_id(name):
    ids = call("account.tax", "search",
               [["company_id", "=", COMPANY_ID], ["name", "=", name]], limit=1)
    return ids[0] if ids else None

# ---------- 1. Activate CGST/SGST parts and link them to their GST group ----------
HALF = {5: "2.5%", 18: "9%", 40: "20%"}
print("GST groups:")
for rate, half in HALF.items():
    for side in ("P", "S"):
        group = tax_id(f"{rate}% GST {side}")
        parts = [tax_id(f"{half} CGST {side}"), tax_id(f"{half} SGST {side}")]
        if not group or None in parts:
            print(f"  MISSING  {rate}% GST {side}  (group={group}, parts={parts})")
            continue
        call("account.tax", "write", parts, {"active": True})
        call("account.tax", "write", [group], {"children_tax_ids": [(4, p) for p in parts]})
        print(f"  OK  {rate}% GST {side} = {half} CGST {side} + {half} SGST {side}")

# ---------- 2. Recalculate tax on the seed POs ----------
line_fields = call("purchase.order.line", "fields_get", attributes=["type"])
TAX_FIELD = "tax_ids" if "tax_ids" in line_fields else "taxes_id"

print("\nRecalculating seed POs:")
pos = call("purchase.order", "search_read", [["origin", "like", "SEED-"]],
           fields=["id", "name"], order="name")
for po in pos:
    lines = call("purchase.order.line", "search_read", [["order_id", "=", po["id"]]],
                 fields=["id", TAX_FIELD])
    for l in lines:
        call("purchase.order.line", "write", [l["id"]], {TAX_FIELD: [(5, 0, 0)]})
        call("purchase.order.line", "write", [l["id"]], {TAX_FIELD: [(6, 0, l[TAX_FIELD])]})
    r = call("purchase.order", "read", [po["id"]],
             fields=["name", "partner_id", "amount_untaxed", "amount_tax", "amount_total"])[0]
    print(f"  {r['name']}  {r['partner_id'][1]:<32} untaxed={r['amount_untaxed']:>10,.2f}  "
          f"tax={r['amount_tax']:>9,.2f}  total={r['amount_total']:>10,.2f}")
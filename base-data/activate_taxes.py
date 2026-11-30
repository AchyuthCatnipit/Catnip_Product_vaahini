import xmlrpc.client

URL, DB, USER, PASSWORD = "http://localhost:8069", "vaahini", "admin", "admin"
COMPANY_ID = 2

# Taxes to switch on (names exactly as in Odoo)
WANTED = [
    "5% GST P", "18% GST P", "40% GST P",       # purchase, same state
    "5% IGST P", "18% IGST P", "40% IGST P",    # purchase, other state
    "5% GST S", "18% GST S", "40% GST S",       # sales, same state
    "5% IGST S", "18% IGST S", "40% IGST S",    # sales, other state
]

common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
uid = common.authenticate(DB, USER, PASSWORD, {})
models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object")
ALL = {"context": {"active_test": False}}

def call(model, method, args, kw=None):
    return models.execute_kw(DB, uid, PASSWORD, model, method, args, kw or {})

taxes = call("account.tax", "search_read",
             [[["company_id", "=", COMPANY_ID], ["name", "in", WANTED]]],
             {"fields": ["name", "children_tax_ids"], **ALL})

ids_to_activate = []
for t in taxes:
    ids_to_activate.append(t["id"])
    ids_to_activate += t["children_tax_ids"]   # CGST/SGST parts of a GST group

call("account.tax", "write", [ids_to_activate, {"active": True}])

found = {t["name"] for t in taxes}
print(f"Activated {len(taxes)} taxes (+ their CGST/SGST parts):")
for name in WANTED:
    print(f"  {'OK     ' if name in found else 'MISSING'}  {name}")

# Set company defaults: 18% GST for new products
default = {t["name"]: t["id"] for t in taxes}
values = {}
if "18% GST P" in default:
    values["account_purchase_tax_id"] = default["18% GST P"]
if "18% GST S" in default:
    values["account_sale_tax_id"] = default["18% GST S"]
if values:
    call("res.company", "write", [[COMPANY_ID], values])
    print("Default taxes set:", ", ".join(k for k in values))
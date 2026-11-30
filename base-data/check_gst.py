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

# 1. Company state
c = call("res.company", "read", [COMPANY_ID], fields=["name", "state_id", "country_id"])[0]
print("Company state:", c["state_id"], "| country:", c["country_id"])

# 2. 18% GST P and its children
g = call("account.tax", "search_read",
         [["company_id", "=", COMPANY_ID], ["name", "=", "18% GST P"]],
         fields=["name", "active", "amount_type", "children_tax_ids"])[0]
print(f"\n{g['name']}: active={g['active']} type={g['amount_type']}")
for ch in call("account.tax", "read", g["children_tax_ids"], fields=["name", "amount", "active"]):
    print(f"   child: {ch['name']}  {ch['amount']}%  active={ch['active']}")

# 3. Taxes on the lines of P00013
line_fields = call("purchase.order.line", "fields_get", attributes=["type"])
tax_field = "tax_ids" if "tax_ids" in line_fields else "taxes_id"
po = call("purchase.order", "search_read", [["name", "=", "P00013"]],
          fields=["partner_id", "fiscal_position_id", "amount_tax"])[0]
print(f"\nP00013 vendor={po['partner_id'][1]}  fiscal position={po['fiscal_position_id']}  tax={po['amount_tax']}")
for l in call("purchase.order.line", "search_read", [["order_id", "=", po["id"]]],
              fields=["name", tax_field]):
    names = [t["name"] for t in call("account.tax", "read", l[tax_field], fields=["name"])]
    print(f"   line: {l['name'][:35]:35}  taxes={names}")
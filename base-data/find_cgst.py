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

taxes = call("account.tax", "search_read",
             [["company_id", "=", COMPANY_ID],
              "|", ["name", "ilike", "CGST"], ["name", "ilike", "SGST"]],
             fields=["id", "name", "amount", "type_tax_use", "active"],
             order="amount")

print(f"CGST/SGST taxes found: {len(taxes)}")
for t in taxes:
    print(f"  id={t['id']:<5} {'ACTIVE  ' if t['active'] else 'archived'}  "
          f"{t['amount']:>5}%  use={t['type_tax_use']:<9} {t['name']}")
import xmlrpc.client

URL, DB, USER, PASSWORD = "http://localhost:8069", "vaahini", "admin", "admin"
COMPANY_ID = 2

common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
uid = common.authenticate(DB, USER, PASSWORD, {})
models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object")

taxes = models.execute_kw(
    DB, uid, PASSWORD, "account.tax", "search_read",
    [[["company_id", "=", COMPANY_ID], ["type_tax_use", "=", "purchase"]]],
    {"fields": ["name", "amount", "active"],
     "context": {"active_test": False},   # include archived taxes
     "order": "amount"},
)

print(f"Total purchase taxes (incl. archived): {len(taxes)}")
for t in taxes:
    status = "ACTIVE  " if t["active"] else "archived"
    print(f"  {status}  {t['amount']:>6}%  {t['name']}")
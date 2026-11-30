import xmlrpc.client

URL = "http://localhost:8069"
DB = "vaahini"
USER = "admin"
PASSWORD = "admin"

# 1. Check that the server is reachable
common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
print("Odoo version:", common.version()["server_version"])

# 2. Log in
uid = common.authenticate(DB, USER, PASSWORD, {})
if not uid:
    raise SystemExit("Login failed - check DB name, user and password")
print("Logged in, user id:", uid)

models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object")

def call(model, method, *args, **kwargs):
    return models.execute_kw(DB, uid, PASSWORD, model, method, list(args), kwargs)

# 3. Find our company
company = call("res.company", "search_read",
               [["name", "=", "VAAHINI Pvt Ltd"]],
               fields=["id", "name", "currency_id", "country_id"])
print("Company:", company)

# 4. Count GST purchase taxes for that company
if company:
    cid = company[0]["id"]
    tax_count = call("account.tax", "search_count",
                     [["type_tax_use", "=", "purchase"], ["company_id", "=", cid]])
    print("Purchase taxes for VAAHINI:", tax_count)
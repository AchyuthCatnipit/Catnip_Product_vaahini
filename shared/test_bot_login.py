from shared.odoo_client import OdooClient

odoo = OdooClient()
user = odoo.read("res.users", [odoo.uid], ["name", "company_id", "company_ids"])[0]
print(f"Logged in as : {user['name']} (uid {odoo.uid})")
print(f"Company      : {user['company_id'][1]}")
print(f"Allowed      : {len(user['company_ids'])} company")

pos = odoo.search_read("purchase.order", [], ["name", "partner_id", "state", "amount_total"],
                       order="name")
print(f"\nPurchase orders the bot can see: {len(pos)}")
for p in pos:
    print(f"  {p['name']}  {p['partner_id'][1]:<32} {p['state']:<9} Rs {p['amount_total']:>10,.2f}")
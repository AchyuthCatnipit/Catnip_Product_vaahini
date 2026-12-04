import xmlrpc.client

URL, DB, USER, PASSWORD = "http://localhost:8069", "vaahini", "admin", "admin"
COMPANY_ID = 2

common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
uid = common.authenticate(DB, USER, PASSWORD, {})
models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object", allow_none=True)


def call(model, method, *args, **kw):
    kw["context"] = {"allowed_company_ids": [COMPANY_ID]}
    try:
        return models.execute_kw(DB, uid, PASSWORD, model, method, list(args), kw)
    except xmlrpc.client.Fault as e:
        if "cannot marshal None" in e.faultString:
            return None
        raise


# 1. Outgoing mail server -> Mailpit (service name 'mailpit' inside Docker)
server = call("ir.mail_server", "search", [["name", "=", "Mailpit"]], limit=1)
values = {"name": "Mailpit", "smtp_host": "mailpit", "smtp_port": 1025,
          "smtp_encryption": "none", "sequence": 1}
if server:
    call("ir.mail_server", "write", server, values)
    print("Mail server: updated Mailpit")
else:
    call("ir.mail_server", "create", values)
    print("Mail server: created Mailpit")

# 2. Valid sender emails for admin and the bot
for login, email in [("admin", "admin@vaahini.local"), ("vaahini_bot", "bot@vaahini.local")]:
    u = call("res.users", "search_read", [["login", "=", login]],
             fields=["partner_id"], limit=1)
    if u:
        call("res.partner", "write", [u[0]["partner_id"][0]], {"email": email})
        print(f"Email set: {login} -> {email}")

# 3. Test email
mail_id = call("mail.mail", "create", {
    "subject": "VAAHINI test email",
    "body_html": "<p>If you can read this in Mailpit, Odoo email works.</p>",
    "email_from": "admin@vaahini.local",
    "email_to": "test@supplier.test",
})
call("mail.mail", "send", [mail_id])
state = call("mail.mail", "search_read", [["id", "=", mail_id]],
             fields=["state", "failure_reason"])
if not state:
    print("Test email: SENT (Odoo removed it from the queue after sending)")
else:
    print("Test email:", state[0]["state"], state[0].get("failure_reason") or "")
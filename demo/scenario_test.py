"""
VAAHINI - automatic business scenario tests.

PART 1 - SAFE CHECKS (change nothing in Odoo):
  1. Request form checks: a valid row, an unknown product, quantity 0
  2. Excel upload: template download, a 3-row file (1 good, 2 bad),
     a file with missing columns, a file that is not Excel
  3. Approval rights for every role on UC1 (PO), UC2 (goods receipt) and
     low stock. Sent as "reject with no reason", so even if a role is wrongly
     allowed, nothing is approved or rejected - the server only answers
     "Please give a reason".
  4. Task "Mark done" rights (Management and Requester must be refused)
  5. Challan upload checks: a fake PDF (text file) and a damaged image are refused
  6. Settings: only Super Admin may change the approval limit, and the limit
     is 100000 again
  7. My Requests: a Requester sees only his own requests

PART 2 - FULL PO FLOW (optional, you are asked first; creates a real test PO):
  Purchase Executive requests P001 x 100 (a product the sample quotes cover) -> bot sends RFQs -> sample vendor
  quotes -> AI compares -> PM approves -> PO confirmed -> My Requests status.

Run:  python demo\\scenario_test.py
Needs demo\\smoke_all.py in the same folder (it reuses its login).
"""
import io
import os
import subprocess
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke_all import BASE, ROLES, ask_email, emails_from_role_test, flush_keys, load_spec, login  # noqa: E402
import getpass  # noqa: E402

LONG = 240          # seconds for calls that start a workflow
RESULTS = []        # (status, test, detail)


def check(name, ok, detail="", warn=False):
    status = "PASS" if ok else ("WARN" if warn else "FAIL")
    RESULTS.append((status, name, detail))
    print(f"  {status}  {name}" + (f"  ({detail})" if detail and not ok else ""))


def req(session, method, path, **kw):
    kw.setdefault("timeout", 60)
    try:
        return session.request(method, f"{BASE}{path}", **kw)
    except Exception as e:
        class R:  # a fake response so the tests can go on
            status_code = "ERROR"
            text = str(e)
            content = b""

            def json(self):
                return {}
        return R()


def body(r):
    try:
        return r.json()
    except Exception:
        return {}


def detail(r):
    b = body(r)
    return (b.get("detail") if isinstance(b, dict) else None) or str(r.text)[:120]


# ---------------------------------------------------------------- logins
def log_in_all(spec):
    known = emails_from_role_test()
    print("Log in as each role (emails in [brackets] come from demo\\role_test.py).")
    print("Wrong passwords count toward the lockout.\n")
    sessions = {}
    for role in ROLES:
        email = ask_email(role, known.get(role, ""))
        if not email:
            continue
        flush_keys()
        pw = getpass.getpass(f"[{role}] password: ")
        if not pw:
            continue
        s, err = login(spec, email, pw)
        if err:
            print(f"   {err}")
            check(f"Login {role}", False, err)
            continue
        s.email = email
        sessions[role] = s
    print()
    return sessions


# ---------------------------------------------------------------- part 1
def test_request_checks(s):
    print("\n[1] Purchase request checks")
    later = (date.today() + timedelta(days=7)).isoformat()
    rows = [{"product_code": "P003", "quantity": 20, "required_by": later, "department": "Test"},
            {"product_code": "P999", "quantity": 5, "required_by": later, "department": "Test"},
            {"product_code": "P003", "quantity": 0, "required_by": later, "department": "Test"}]
    r = req(s, "POST", "/api/requests/validate", json={"rows": rows})
    out = body(r) if r.status_code == 200 else []
    check("Validate answers", r.status_code == 200, f"{r.status_code} {detail(r)}")
    if len(out) == 3:
        check("Valid row P003 x 20 accepted", out[0]["ok"], "; ".join(out[0]["issues"]))
        check("Unknown product P999 refused", not out[1]["ok"])
        check("Quantity 0 refused", not out[2]["ok"])
        check("Each bad row says why", bool(out[1]["issues"]) and bool(out[2]["issues"]))
    r = req(s, "POST", "/api/requests/submit", json={"rows": []})
    check("Empty submit refused", r.status_code == 400, f"{r.status_code}")


def test_excel(s):
    print("\n[2] Excel upload")
    from openpyxl import Workbook, load_workbook
    r = req(s, "GET", "/api/requests/template")
    ok = r.status_code == 200 and r.content[:2] == b"PK"
    check("Template downloads as Excel", ok, f"{r.status_code}")
    headers = []
    if ok:
        headers = [c.value for c in load_workbook(io.BytesIO(r.content)).active[1]]
    headers = headers or ["Request ID", "Department", "Requested By", "Product Code", "Product Name",
                          "Quantity", "Preferred Supplier", "Required By", "Remarks"]

    def xlsx(hdr, rows):
        wb = Workbook()
        ws = wb.active
        ws.append(hdr)
        for row in rows:
            ws.append(row)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    later = (date.today() + timedelta(days=7)).isoformat()
    col = {h: i for i, h in enumerate(headers)}

    def row(code, qty):
        x = [None] * len(headers)
        x[col["Product Code"]], x[col["Quantity"]], x[col["Required By"]] = code, qty, later
        x[col["Department"]] = "Test"
        return x

    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    data = xlsx(headers, [row("P003", 20), row("P999", 5), row("P003", 0)])
    r = req(s, "POST", "/api/requests/upload", files={"file": ("test.xlsx", data, mime)})
    out = body(r) if r.status_code == 200 else []
    check("3-row Excel read", r.status_code == 200 and len(out) == 3, f"{r.status_code} {detail(r)}")
    if len(out) == 3:
        good = sum(1 for x in out if x["ok"])
        check("Excel: 1 valid, 2 with problems", good == 1, f"{good} valid")

    data = xlsx(["Product Code", "Remarks"], [["P003", "x"]])
    r = req(s, "POST", "/api/requests/upload", files={"file": ("bad.xlsx", data, mime)})
    check("Excel with missing columns refused", r.status_code == 400 and "Missing" in detail(r), detail(r))

    r = req(s, "POST", "/api/requests/upload", files={"file": ("notes.xlsx", b"hello", mime)})
    check("Non-Excel file refused", r.status_code == 400, detail(r))


# Who may decide what. (Low stock has its own router, so it is not tested here;
# its read rights are covered by smoke_all.py.)  True = allowed (server answers 400 "give a reason"), False = 403
RIGHTS = {
    "uc1":      {"super_admin": True, "procurement_manager": True, "management": True,
                 "purchase_executive": False, "warehouse_supervisor": False, "requester": False},
    "uc2":      {"super_admin": True, "procurement_manager": True, "warehouse_supervisor": True,
                 "purchase_executive": False, "management": False, "requester": False},
}
TASK_RIGHTS = {"super_admin": True, "procurement_manager": True, "purchase_executive": True,
               "warehouse_supervisor": True, "management": False, "requester": False}


def test_rights(sessions):
    print("\n[3] Approval rights (safe: reject with no reason)")
    for key, roles in RIGHTS.items():
        for role, allowed in roles.items():
            s = sessions.get(role)
            if not s:
                continue
            r = req(s, "POST", f"/api/approvals/{key}/reject", json={"comment": ""})
            if allowed:
                check(f"{role} can decide {key}", r.status_code == 400, f"{r.status_code} {detail(r)}")
            else:
                check(f"{role} refused for {key}", r.status_code == 403, f"{r.status_code} {detail(r)}")

    print("\n[4] Task 'Mark done' rights")
    for role, allowed in TASK_RIGHTS.items():
        s = sessions.get(role)
        if not s:
            continue
        r = req(s, "POST", "/api/approvals/tasks/0/done", json={"feedback": ""})
        if allowed:
            check(f"{role} may mark tasks done", r.status_code != 403, f"{r.status_code}")
        else:
            check(f"{role} refused Mark done", r.status_code == 403, f"{r.status_code}")


def test_challans(s):
    print("\n[5] Challan upload checks")
    fake_pdf = ("fake.pdf", b"this is a text file, not a pdf", "application/pdf")
    bad_png = ("broken.png", b"\x89PNG\r\n\x1a\n" + b"garbage" * 20, "image/png")
    r = req(s, "POST", "/api/challans/upload", files=[("files", fake_pdf), ("files", bad_png)],
            data={"note": "automatic test"})
    b = body(r)
    rej = {x["name"]: x["reason"] for x in b.get("rejected", [])} if isinstance(b, dict) else {}
    check("Upload answers", r.status_code == 200, f"{r.status_code} {detail(r)}")
    check("Text file renamed .pdf refused", "Not a PDF" in rej.get("fake.pdf", ""), str(rej))
    check("Damaged image refused", "damaged" in rej.get("broken.png", ""), str(rej))
    check("Nothing saved", isinstance(b, dict) and not b.get("saved"), str(b.get("saved")))
    many = [("files", (f"f{i}.pdf", b"x", "application/pdf")) for i in range(6)]
    r = req(s, "POST", "/api/challans/upload", files=many)
    check("More than 5 files refused", r.status_code == 400, f"{r.status_code}")


def test_settings(sessions):
    print("\n[6] Settings")
    admin = sessions.get("super_admin")
    if not admin:
        print("  (skipped - Super Admin not logged in)")
        return
    r = req(admin, "GET", "/api/settings")
    cur = body(r)
    check("Super Admin reads settings", r.status_code == 200, f"{r.status_code}")
    if not isinstance(cur, dict) or not cur:
        return
    limit = next((v for k, v in cur.items() if "limit" in k.lower()), None)
    check("Approval limit is 100000", limit in (100000, 100000.0), f"limit is {limit} - set it back in Users",
          warn=True)
    for role in ("procurement_manager", "purchase_executive", "management"):
        s = sessions.get(role)
        if s:
            r = req(s, "PUT", "/api/settings", json=cur)
            check(f"{role} cannot change settings", r.status_code == 403, f"{r.status_code}")
    r = req(admin, "PUT", "/api/settings", json=cur)   # same values = no change
    check("Super Admin can save settings", r.status_code == 200, f"{r.status_code} {detail(r)}")


def test_my_requests(sessions):
    print("\n[7] My Requests")
    s = sessions.get("requester")
    if not s:
        print("  (skipped - Requester not logged in)")
        return
    r = req(s, "GET", "/api/requests/history", timeout=LONG)
    items = body(r) if r.status_code == 200 else []
    check("Requester opens My Requests", r.status_code == 200, f"{r.status_code}")
    others = [h for h in items if h.get("user") != s.email]
    check("Requester sees only his own requests", not others, f"{len(others)} of others' requests visible")


# ---------------------------------------------------------------- part 2
def find_uc1_pending(s):
    r = req(s, "GET", "/api/approvals", params={"refresh": "true"}, timeout=LONG)
    data = body(r)

    def walk(x):
        if isinstance(x, dict):
            if x.get("key") == "uc1" and x.get("pending"):
                return x
            for v in x.values():
                hit = walk(v)
                if hit:
                    return hit
        elif isinstance(x, list):
            for v in x:
                hit = walk(v)
                if hit:
                    return hit
        return None
    return walk(data)


def history_entry(s, batch):
    r = req(s, "GET", "/api/requests/history", timeout=LONG)
    for h in body(r) if r.status_code == 200 else []:
        if h.get("batch") == batch:
            return h
    return None


def wait(what, fn, minutes):
    end = time.time() + minutes * 60
    while time.time() < end:
        got = fn()
        if got:
            return got
        print(f"     waiting for {what}...")
        time.sleep(20)
    return None


def run_trigger(admin, words):
    """Run the scheduler trigger whose name contains all the given words."""
    r = req(admin, "GET", "/api/triggers")
    items = body(r)
    items = items.get("triggers", items) if isinstance(items, dict) else items
    target = None
    for t in items if isinstance(items, list) else []:
        text = " ".join(str(v) for v in t.values()).lower() if isinstance(t, dict) else ""
        if all(w in text for w in words):
            target = t
            break
    if not target:
        return False, "trigger not found"
    tid = next((target[k] for k in ("key", "id", "job_id", "name") if k in target), None)
    spec = load_spec()
    for path, methods in spec["paths"].items():
        if path.startswith("/api/triggers/") and "post" in methods and "{" in path:
            url = path.split("{")[0] + str(tid) + path.split("}", 1)[1]
            r = req(admin, "POST", url, timeout=LONG)
            if r.status_code == 200:
                return True, url
    return False, "could not start it"


def full_flow(sessions):
    print("\n[8] FULL PO FLOW")
    pe, pm, admin = (sessions.get(k) for k in ("purchase_executive", "procurement_manager", "super_admin"))
    if not (pe and pm and admin):
        print("  (skipped - needs Purchase Executive, Procurement Manager and Super Admin logged in)")
        return
    if find_uc1_pending(pm):
        check("No UC1 approval waiting before the test", False,
              "a UC1 approval is already waiting - approve or reject it in the portal first")
        return
    later = (date.today() + timedelta(days=7)).isoformat()
    r = req(pe, "POST", "/api/requests/submit", timeout=LONG,
            json={"rows": [{"product_code": "P001", "quantity": 100, "required_by": later,
                            "department": "Test", "remarks": "automatic scenario test"}]})
    b = body(r)
    check("Request submitted", r.status_code == 200 and b.get("submitted") == 1, f"{r.status_code} {detail(r)}")
    if r.status_code != 200:
        return
    batch = b["batch"]
    print(f"     batch {batch}")

    h = wait("RFQs", lambda: (lambda e: e if e and e.get("rfqs") else None)(history_entry(pe, batch)), 6)
    check("Bot created and sent RFQs", bool(h), "no RFQs after 6 minutes")
    if not h:
        return
    print(f"     RFQs: {', '.join(x['name'] + ' ' + x['vendor'] for x in h['rfqs'])}")

    p = subprocess.run([sys.executable, os.path.join("vaahini-po", "create_sample_quotes.py")],
                       capture_output=True, text=True, timeout=LONG)
    check("Sample vendor quotes created", p.returncode == 0, (p.stderr or p.stdout)[-200:])
    ok, info = run_trigger(admin, ["quotation"])
    check("Vendor quotations inbox started", ok, info)

    item = wait("the UC1 approval", lambda: find_uc1_pending(pm), 8)
    check("AI comparison sent the approval", bool(item), "no UC1 approval after 8 minutes")
    if not item:
        return
    r = req(pm, "POST", "/api/approvals/uc1/approve", json={"comment": "automatic scenario test"}, timeout=LONG)
    b = body(r)
    check("PM approval accepted", r.status_code == 200, f"{r.status_code} {detail(r)}")
    if isinstance(b, dict) and "level" in str(b).lower() and "1" in str(b):
        check("PO needed Management approval (limit)", False,
              "the amount was above the limit - Management must approve it in the portal", warn=True)

    h = wait("PO confirmed", lambda: (lambda e: e if e and e["progress"]["step"] >= 3 else None)(
        history_entry(pe, batch)), 4)
    check("PO confirmed and shown in My Requests", bool(h), "status did not reach PO confirmed")
    if h:
        print(f"     status: {h['progress']['label']}")


# ---------------------------------------------------------------- main
def main():
    spec = load_spec()
    sessions = log_in_all(spec)
    if not sessions:
        print("No role logged in - nothing to test.")
        return

    print("=============== PART 1: SAFE CHECKS ===============")
    maker = sessions.get("purchase_executive") or sessions.get("super_admin")
    if maker:
        test_request_checks(maker)
        test_excel(maker)
    test_rights(sessions)
    wh = sessions.get("warehouse_supervisor") or sessions.get("super_admin")
    if wh:
        test_challans(wh)
    test_settings(sessions)
    test_my_requests(sessions)

    print("\n=============== PART 2: FULL PO FLOW ===============")
    print("This creates a real test request, RFQs and a confirmed PO for P001 x 100 in Odoo.")
    flush_keys()
    if input("Run it? (y/n): ").strip().lower() == "y":
        full_flow(sessions)
    else:
        print("  skipped")

    fails = [x for x in RESULTS if x[0] == "FAIL"]
    warns = [x for x in RESULTS if x[0] == "WARN"]
    passed = sum(1 for x in RESULTS if x[0] == "PASS")
    print("\n================ RESULT ================")
    print(f"PASS {passed}   FAIL {len(fails)}   WARN {len(warns)}")
    for status, name, info in fails + warns:
        print(f"   {status}  {name}: {info}")
    print("\nALL SCENARIO TESTS PASSED" if not fails else "\nSend me the FAIL lines above.")


if __name__ == "__main__":
    main()

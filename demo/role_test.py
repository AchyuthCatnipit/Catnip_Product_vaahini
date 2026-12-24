"""VAAHINI role test - logs in as each test user and checks what the SERVER allows. Changes nothing.
Run from D:\\VAAHINI with uvicorn running:   python demo\\role_test.py
"""
import getpass
import sys

import requests

sys.path.insert(0, ".")
from portal.backend.permissions import can  # noqa: E402
from portal.backend.services import role_filter  # noqa: E402
from portal.backend.services.notifications import KIND_PERM  # noqa: E402

BASE = "http://localhost:8000/api"

# >>> Edit these emails to match the test users you created on the Users page <<<
USERS = {
    "super_admin": "catnipadmin@gmail.com",
    "procurement_manager": "pm.test@vaahini.local",
    "purchase_executive": "pe.test@vaahini.local",
    "warehouse_supervisor": "wh.test@vaahini.local",
    "requester": "req.test@vaahini.local",
    "management": "mg.test@vaahini.local",
}

SA, PM, PE, WH, RQ, MG = ("super_admin", "procurement_manager", "purchase_executive",
                          "warehouse_supervisor", "requester", "management")
EVERYONE = {SA, PM, PE, WH, RQ, MG}
STAFF = {SA, PM, PE, WH, MG}

# (what, method, path, json body, roles that MUST be allowed - everyone else MUST be blocked)
CHECKS = [
    ("Dashboard", "GET", "/dashboard", None, STAFF),
    ("Purchase orders", "GET", "/purchase/orders?state=po", None, STAFF),
    ("Vendors list", "GET", "/purchase/vendors", None, STAFF),
    ("Product page", "GET", "/products/999999", None, STAFF),
    ("Activity tasks", "GET", "/activity/tasks", None, STAFF),
    ("Reports", "GET", "/reports", None, {SA, PM, MG}),
    ("Approvals history", "GET", "/approval-history", None, {SA, PM, MG}),
    ("Create request (0 rows)", "POST", "/requests/validate", {"rows": []}, {SA, PM, PE, RQ}),
    ("Upload challan (no file)", "POST", "/challans/upload", None, {SA, PM, WH}),
    ("Approval centre", "GET", "/approvals", None, STAFF),
    ("Decide PO approval (no-op)", "POST", "/approvals/uc1/reject", {"comment": ""}, {SA, PM, MG}),
    ("Decide goods receipt (no-op)", "POST", "/approvals/uc2/reject", {"comment": ""}, {SA, PM, WH}),
    ("Mark task done (fake id)", "POST", "/approvals/tasks/0/done", {"feedback": ""}, {SA, PM, PE, WH}),
    ("Low-stock alerts", "GET", "/lowstock/alerts", None, {SA, PM}),
    ("Triggers", "GET", "/triggers", None, {SA}),
    ("Users", "GET", "/users", None, {SA}),
    ("Audit log", "GET", "/audit", None, {SA}),
    ("Notifications", "GET", "/notifications", None, EVERYONE),
    ("My profile", "GET", "/profile", None, EVERYONE),
]

GREEN, RED, YELLOW, CYAN, END = "\033[92m", "\033[91m", "\033[93m", "\033[96m", "\033[0m"
fails = 0


def line(ok, text, extra=""):
    global fails
    if not ok:
        fails += 1
    print(f"  {GREEN + 'PASS' if ok else RED + 'FAIL'}{END}  {text:<44} {extra}")


class _U:  # minimal user object for can()
    def __init__(self, role):
        self.role = role


def test_role(role, email):
    pw = getpass.getpass(f"\nPassword for {role} ({email}) - Enter to skip: ")
    if not pw:
        print(f"{YELLOW}  skipped{END}")
        return
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        line(False, "Login", f"{r.status_code} {r.json().get('detail', '')}")
        return
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    me = s.get(f"{BASE}/auth/me", timeout=30).json()
    line(me.get("role") == role, "Login and role", f"role = {me.get('role')}")

    # 1. permissions
    for what, method, path, body, allowed in CHECKS:
        try:
            resp = s.request(method, BASE + path, json=body, timeout=120)
        except requests.RequestException as e:
            line(False, what, f"request failed: {e}")
            continue
        should = role in allowed
        if resp.status_code >= 500:
            line(False, what, f"server error {resp.status_code}")
        elif should:
            line(resp.status_code != 403, f"{what}: allowed", f"({resp.status_code})")
        else:
            line(resp.status_code == 403, f"{what}: blocked", f"({resp.status_code})")

    u = _U(role)
    # 2. activity feed - only this role's areas
    feed = s.get(f"{BASE}/activity/feed", timeout=120)
    if feed.status_code == 200:
        if role in role_filter.ALL:
            line(True, "Activity feed: everything", f"{len(feed.json())} rows")
        else:
            ok_areas = role_filter.FEED_FOR.get(role, set())
            bad = [f for f in feed.json() if role_filter.event_area(f) not in ok_areas]
            line(not bad, "Activity feed: only own areas", f"{len(feed.json())} rows, {len(bad)} wrong")

    # 3. activity tasks - only this role's task types
    tasks = s.get(f"{BASE}/activity/tasks", timeout=120)
    if tasks.status_code == 200:
        if role in role_filter.ALL:
            line(True, "Activity tasks: everything", f"{len(tasks.json())} tasks")
        else:
            ok_types = role_filter.TASKS_FOR.get(role, set())
            bad = [t for t in tasks.json() if role_filter.task_type(t) not in ok_types]
            line(not bad, "Activity tasks: only own types", f"{len(tasks.json())} tasks, {len(bad)} wrong")

    # 4. notifications - only this role's types
    notes = s.get(f"{BASE}/notifications", timeout=120)
    if notes.status_code == 200:
        items = notes.json().get("items", [])
        bad = [n for n in items if not can(u, KIND_PERM.get(n.get("kind"), "admin"))]
        line(not bad, "Notifications: only own types", f"{len(items)} shown, {len(bad)} wrong")


def main():
    try:
        requests.get(f"{BASE}/../openapi.json", timeout=5)
    except requests.RequestException:
        print(f"{RED}Backend not reachable on http://localhost:8000 - start uvicorn first.{END}")
        sys.exit(2)
    print(f"{CYAN}=== VAAHINI role test - nothing is changed ==={END}")
    for role, email in USERS.items():
        print(f"\n{CYAN}--- {role} ---{END}")
        test_role(role, email)
    print()
    print(f"{GREEN}ALL ROLE CHECKS PASSED{END}" if fails == 0 else f"{RED}{fails} CHECK(S) FAILED - see red lines{END}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
"""
VAAHINI - automatic test of every API for every role.

What it checks:
  1. Security: every /api route refuses a visitor who is not logged in.
  2. For each role you log in with: calls every GET API of the backend and
     records the answer. It flags:
       - any 500 error or crash (a bug)
       - any timeout (slower than 20 seconds)
       - Super Admin getting 403 anywhere (he must see everything)
       - 401 after a good login (login/session bug)
  3. Writes a full report to logs/smoke_report.csv (logs/ is not committed).

It changes NOTHING in Odoo or the portal: it only reads (GET).
Passwords are asked with getpass and never saved.
A wrong password counts toward the lockout, so the script never retries a login.

Run:  python demo\\smoke_all.py
"""
import csv
import getpass
import os
import sys
import time

try:
    import requests
except ImportError:
    print("Run first:  pip install requests")
    sys.exit(1)

BASE = os.environ.get("VAAHINI_API", "http://localhost:8000")
TIMEOUT = 20

ROLES = [
    "super_admin",
    "procurement_manager",
    "purchase_executive",
    "warehouse_supervisor",
    "requester",
    "management",
]

# Routes that are allowed to answer without login
PUBLIC_WORDS = ("login", "forgot", "reset", "health", "openapi", "docs")

# GET routes we never call (they log out or download very large files)
SKIP_WORDS = ("logout",)


def load_spec():
    try:
        r = requests.get(f"{BASE}/openapi.json", timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"Backend not reachable at {BASE}: {e}")
        print("Start it first: uvicorn portal.backend.main:app --port 8000")
        sys.exit(1)


def get_routes(spec):
    """All GET /api routes without {path} parameters."""
    routes = []
    for path, methods in spec.get("paths", {}).items():
        if not path.startswith("/api"):
            continue
        if "{" in path:
            continue
        if any(w in path for w in SKIP_WORDS):
            continue
        if "get" in methods:
            routes.append(path)
    return sorted(routes)


def find_login(spec):
    for path, methods in spec.get("paths", {}).items():
        if path.endswith("/login") and "post" in methods:
            return path, methods["post"]
    print("Could not find the login route in openapi.json")
    sys.exit(1)


def login_fields(spec, op):
    """Work out if login takes a form or JSON, and the field names."""
    content = op.get("requestBody", {}).get("content", {})
    if "application/x-www-form-urlencoded" in content or "multipart/form-data" in content:
        return "form", "username"
    schema = content.get("application/json", {}).get("schema", {})
    if "$ref" in schema:
        name = schema["$ref"].split("/")[-1]
        schema = spec.get("components", {}).get("schemas", {}).get(name, {})
    props = schema.get("properties", {})
    user_field = "email" if "email" in props else "username"
    return "json", user_field


def login(spec, email, password):
    path, op = find_login(spec)
    kind, user_field = login_fields(spec, op)
    s = requests.Session()
    url = f"{BASE}{path}"
    if kind == "form":
        r = s.post(url, data={user_field: email, "password": password}, timeout=TIMEOUT)
    else:
        r = s.post(url, json={user_field: email, "password": password}, timeout=TIMEOUT)
    if r.status_code != 200:
        return None, f"login failed ({r.status_code}): {r.text[:150]}"
    try:
        j = r.json()
    except Exception:
        j = {}
    token = j.get("access_token") or j.get("token")
    if token:
        s.headers["Authorization"] = f"Bearer {token}"
    return s, None


def flush_keys():
    """Throw away keys that were pasted before the prompt (Windows)."""
    try:
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getwch()
    except Exception:
        pass


def emails_from_role_test():
    """Read the test emails from demo/role_test.py (USERS) without running it."""
    import ast
    path = os.path.join("demo", "role_test.py")
    found = {}
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except Exception:
        return found
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "USERS" for t in node.targets
        ):
            try:
                users = ast.literal_eval(node.value)
            except Exception:
                return found
            items = users.items() if isinstance(users, dict) else enumerate(users)
            for key, val in items:
                role, email = None, None
                if isinstance(key, str) and key in ROLES:
                    role = key
                if isinstance(val, str) and "@" in val:
                    email = val
                elif isinstance(val, dict):
                    email = val.get("email") or val.get("login")
                    role = role or val.get("role")
                elif isinstance(val, (list, tuple)):
                    for x in val:
                        if isinstance(x, str) and "@" in x:
                            email = x
                        elif isinstance(x, str) and x in ROLES:
                            role = x
                if role in ROLES and email:
                    found[role] = email
    return found


def ask_email(role, default):
    while True:
        flush_keys()
        hint = f" [{default}]" if default else ""
        email = input(f"[{role}] email{hint}: ").strip() or default
        if email:
            return email
        flush_keys()
        if input(f"   Skip {role}? (y/n): ").strip().lower() == "y":
            return ""


def call(session, path):
    t0 = time.time()
    try:
        r = session.get(f"{BASE}{path}", timeout=TIMEOUT)
        ms = int((time.time() - t0) * 1000)
        return r.status_code, ms, r.text[:200].replace("\n", " ")
    except requests.Timeout:
        return "TIMEOUT", TIMEOUT * 1000, ""
    except Exception as e:
        return "ERROR", int((time.time() - t0) * 1000), str(e)[:200]


def main():
    spec = load_spec()
    routes = get_routes(spec)
    print(f"\nFound {len(routes)} GET APIs to test.\n")

    rows = []      # for the CSV
    problems = []  # (who, path, status, detail)

    # ---------- 1. Not logged in ----------
    print("=== 1. Security: calling every API without login ===")
    anon = requests.Session()
    for path in routes:
        status, ms, text = call(anon, path)
        rows.append(["(not logged in)", path, status, ms, text])
        public = any(w in path for w in PUBLIC_WORDS)
        if status == 200 and not public:
            problems.append(("(not logged in)", path, status, "answers without login"))
        elif status in ("TIMEOUT", "ERROR") or (isinstance(status, int) and status >= 500):
            problems.append(("(not logged in)", path, status, text))
    print("   done\n")

    # ---------- 2. Each role ----------
    print("=== 2. Every API for every role ===")
    known = emails_from_role_test()
    print("Emails in [brackets] come from demo\\role_test.py: press Enter to use them,")
    print("or type another email. Then type the password (it will not show).")
    print("Wrong passwords count toward the lockout.\n")
    summary = []
    for role in ROLES:
        email = ask_email(role, known.get(role, ""))
        if not email:
            summary.append((role, "skipped", "", "", ""))
            continue
        flush_keys()
        pw = getpass.getpass(f"[{role}] password: ")
        if not pw:
            print("   no password typed - skipped")
            summary.append((role, "skipped", "", "", ""))
            continue
        session, err = login(spec, email, pw)
        if err:
            print(f"   {err}")
            problems.append((role, "LOGIN", "-", err))
            summary.append((role, "login failed", "", "", ""))
            continue

        ok = denied = fail = 0
        for path in routes:
            status, ms, text = call(session, path)
            rows.append([role, path, status, ms, text])
            if status == 200:
                ok += 1
            elif status == 403:
                denied += 1
                if role == "super_admin":
                    problems.append((role, path, status, "Super Admin was refused"))
            elif status == 401:
                fail += 1
                problems.append((role, path, status, "401 after login (session problem)"))
            elif status in ("TIMEOUT", "ERROR") or (isinstance(status, int) and status >= 500):
                fail += 1
                problems.append((role, path, status, text))
            elif isinstance(status, int) and status >= 400 and status not in (404, 405, 422):
                fail += 1
                problems.append((role, path, status, text))
        summary.append((role, "ok", ok, denied, fail))
        print(f"   {role}: allowed {ok}, refused {denied}, problems {fail}")

    # ---------- 3. Report ----------
    os.makedirs("logs", exist_ok=True)
    report = os.path.join("logs", "smoke_report.csv")
    with open(report, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["who", "api", "status", "ms", "answer (first 200 chars)"])
        w.writerows(rows)

    slow = [r for r in rows if isinstance(r[3], int) and r[3] > 5000]

    print("\n================ RESULT ================")
    for role, state, ok, denied, fail in summary:
        if state == "ok":
            print(f"{role:22} allowed {ok:3}  refused {denied:3}  problems {fail}")
        else:
            print(f"{role:22} {state}")
    if slow:
        print(f"\nSlow APIs (over 5 seconds): {len(slow)}")
        for r in slow[:10]:
            print(f"   {r[0]:22} {r[1]}  {r[3]} ms")
    tested = [s for s in summary if s[1] == "ok"]
    if not tested and not problems:
        print("\nNO ROLE WAS TESTED - only the not-logged-in security check ran.")
        print(f"Full report: {report}")
        return
    if problems:
        print(f"\nPROBLEMS FOUND: {len(problems)}")
        for who, path, status, detail in problems:
            print(f"   [{who}] {path} -> {status}  {detail[:120]}")
        print(f"\nFull report: {report}")
        print("Send me the PROBLEMS list above.")
    else:
        print("\nALL API TESTS PASSED")
        print(f"Full report: {report}")


if __name__ == "__main__":
    main()
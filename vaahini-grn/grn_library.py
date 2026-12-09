"""Use Case 2 - Steps 1 & 2: pending POs + collect delivery challans (email inbox + drop folder)."""
import hashlib
import json
import shutil
import urllib.request
from datetime import datetime
from pathlib import Path

from shared.odoo_client import OdooClient

HERE = Path(__file__).resolve().parent
INBOX = HERE / "input" / "inbox"        # every collected challan lands here
DROP = HERE / "input" / "drop"          # warehouse drops scanned challans here
REGISTRY = HERE / "output" / "challan_registry.json"
MAILPIT = "http://localhost:8025/api/v1"
BOT_EMAIL = "bot@vaahini.local"
ALLOWED = {".pdf", ".png", ".jpg", ".jpeg"}

_odoo = None


def _client():
    global _odoo
    if _odoo is None:
        _odoo = OdooClient()
    return _odoo


# ---------------------------------------------------------------- Step 1
def get_pending_pos():
    """Confirmed POs whose goods are not fully received, with pending qty per line."""
    odoo = _client()
    pos = odoo.search_read("purchase.order",
                           [["state", "=", "purchase"], ["receipt_status", "in", ["pending", "partial"]]],
                           ["id", "name", "partner_id", "date_planned"], order="name")
    result = []
    for po in pos:
        lines = odoo.search_read("purchase.order.line", [["order_id", "=", po["id"]]],
                                 ["id", "product_id", "product_qty", "qty_received"])
        result.append({
            "po": po["name"], "po_id": po["id"], "vendor": po["partner_id"][1],
            "partner_id": po["partner_id"][0],
            "expected": (po["date_planned"] or "")[:10],
            "lines": [{"line_id": l["id"], "product": l["product_id"][1],
                       "product_id": l["product_id"][0], "ordered": l["product_qty"],
                       "received": l["qty_received"],
                       "pending": l["product_qty"] - l["qty_received"]} for l in lines],
        })
    return result


# ---------------------------------------------------------------- registry helpers
def _load_registry():
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text(encoding="utf-8"))
    return []


def _save_registry(entries):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _mailpit(path, raw=False):
    with urllib.request.urlopen(MAILPIT + path, timeout=15) as resp:
        return resp.read() if raw else json.load(resp)


# ---------------------------------------------------------------- Step 2
def collect_new_challans():
    """Download challan attachments from the inbox and pick up files from the drop folder.
    Returns only documents not collected before."""
    INBOX.mkdir(parents=True, exist_ok=True)
    DROP.mkdir(parents=True, exist_ok=True)
    registry = _load_registry()
    known = {e["doc_id"] for e in registry}
    new = []

    # a) email inbox
    for m in _mailpit("/messages?limit=200").get("messages", []):
        to = [t.get("Address", "").lower() for t in m.get("To", [])]
        if BOT_EMAIL not in to or not m.get("Attachments"):
            continue
        detail = _mailpit(f"/message/{m['ID']}")
        for att in detail.get("Attachments", []):
            name = att.get("FileName", "")
            if Path(name).suffix.lower() not in ALLOWED:
                continue
            doc_id = f"mail:{m['ID']}:{att['PartID']}"
            if doc_id in known:
                continue
            target = INBOX / f"{m['ID'][:8]}_{name}"
            target.write_bytes(_mailpit(f"/message/{m['ID']}/part/{att['PartID']}", raw=True))
            new.append({"doc_id": doc_id, "source": "email", "file": str(target),
                        "from_email": m["From"]["Address"], "subject": m.get("Subject", ""),
                        "received": m.get("Created", ""), "sha256": _sha256(target),
                        "status": "collected"})

    # b) drop folder (scanned paper challans)
    for f in sorted(DROP.iterdir()):
        if not f.is_file() or f.suffix.lower() not in ALLOWED:
            continue
        digest = _sha256(f)
        doc_id = f"drop:{f.name}:{digest[:12]}"
        target = INBOX / f"drop_{f.name}"
        shutil.move(str(f), target)          # move out of the drop folder once picked up
        if doc_id in known:
            continue
        new.append({"doc_id": doc_id, "source": "drop folder", "file": str(target),
                    "from_email": "", "subject": f"Scanned file {f.name}",
                    "received": datetime.now().isoformat(timespec="seconds"),
                    "sha256": digest, "status": "collected"})

    _save_registry(registry + new)
    return new


def registry_summary():
    entries = _load_registry()
    return {"total": len(entries),
            "by_status": {s: sum(1 for e in entries if e["status"] == s)
                          for s in sorted({e["status"] for e in entries})}}
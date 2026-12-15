"""Prepares a fresh demo run: archives old reports/state, empties Mailpit, cancels open UC1 RFQs.
Odoo history is kept - each demo creates new RFQ/PO numbers."""
import shutil
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shared.odoo_client import OdooClient  # noqa: E402

TO_ARCHIVE = ["vaahini-po/output", "vaahini-po/input/quotes",
              "vaahini-grn/output", "vaahini-grn/input"]


def main():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive = ROOT / "demo" / "archive" / stamp
    for rel in TO_ARCHIVE:
        src = ROOT / rel
        if src.exists() and any(src.iterdir()):
            dest = archive / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            print(f"Archived  {rel}")
        src.mkdir(parents=True, exist_ok=True)

    req = urllib.request.Request("http://localhost:8025/api/v1/messages", method="DELETE")
    urllib.request.urlopen(req, timeout=10)
    print("Mailpit   inbox emptied")

    odoo = OdooClient()
    open_rfqs = odoo.search_read("purchase.order", [["origin", "=like", "UC1 %"],
                                                    ["state", "in", ["draft", "sent"]]], ["id", "name"])
    for r in open_rfqs:
        odoo.call("purchase.order", "button_cancel", [r["id"]])
    print(f"Odoo      cancelled {len(open_rfqs)} leftover UC1 RFQ(s)")
    print(f"\nReady for a fresh demo. Old files are in demo\\archive\\{stamp}")


if __name__ == "__main__":
    main()
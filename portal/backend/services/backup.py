"""Daily safe copy of the portal database (users, roles, settings, notifications, audit log)."""
import sqlite3
from datetime import datetime
from pathlib import Path

from ..config import ROOT
from ..db import engine

BACKUP_DIR = ROOT / "backups" / "portal"
KEEP = 14


def backup_portal_db():
    src = Path(engine.url.database)
    if not src.is_absolute():
        src = (ROOT / src).resolve()
    if not src.exists():
        raise FileNotFoundError(f"Portal database not found: {src}")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"portal-{datetime.now():%Y%m%d-%H%M}.db"

    # SQLite's backup API makes a consistent copy even while the portal is writing to it
    with sqlite3.connect(str(src)) as source, sqlite3.connect(str(target)) as dest:
        source.backup(dest)

    old = sorted(BACKUP_DIR.glob("portal-*.db"))[:-KEEP]
    for f in old:
        f.unlink(missing_ok=True)
    size_kb = target.stat().st_size // 1024
    return f"Portal database backed up ({size_kb} KB) - keeping the last {KEEP} copies"
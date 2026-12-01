"""Shared Odoo connector for all VAAHINI bots and agents."""
import logging
import os
import time
import xmlrpc.client
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
logger = logging.getLogger("odoo_client")
if not logger.handlers:
    handler = logging.FileHandler(LOG_DIR / "odoo_client.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class OdooError(Exception):
    """Raised when Odoo refuses a call."""


class OdooClient:
    def __init__(self):
        missing = [k for k in ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_API_KEY", "ODOO_COMPANY_ID")
                   if not os.getenv(k)]
        if missing:
            raise OdooError(f"Missing in .env: {', '.join(missing)}")

        self.url = os.environ["ODOO_URL"]
        self.db = os.environ["ODOO_DB"]
        self.user = os.environ["ODOO_USER"]
        self._key = os.environ["ODOO_API_KEY"]
        self.company_id = int(os.environ["ODOO_COMPANY_ID"])
        self.context = {"allowed_company_ids": [self.company_id]}

        common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self.uid = common.authenticate(self.db, self.user, self._key, {})
        if not self.uid:
            logger.error("Login failed for %s", self.user)
            raise OdooError("Login failed - check ODOO_USER and ODOO_API_KEY in .env")
        self._models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object", allow_none=True)
        logger.info("Logged in as %s (uid %s), company %s", self.user, self.uid, self.company_id)

    # ---- core call -------------------------------------------------------
    def call(self, model, method, *args, **kwargs):
        kwargs["context"] = {**self.context, **kwargs.get("context", {})}
        start = time.time()
        try:
            result = self._models.execute_kw(self.db, self.uid, self._key,
                                              model, method, list(args), kwargs)
        except xmlrpc.client.Fault as e:
            if "cannot marshal None" in e.faultString:
                result = None  # Odoo did the work; it just returned nothing
            else:
                short = e.faultString.strip().splitlines()[-1]
                logger.error("%s.%s FAILED: %s", model, method, short)
                raise OdooError(f"{model}.{method}: {short}") from None
        logger.info("%s.%s ok (%d ms)", model, method, (time.time() - start) * 1000)
        return result

    # ---- helpers ---------------------------------------------------------
    def search_read(self, model, domain, fields, limit=None, order=None):
        kw = {"fields": fields}
        if limit:
            kw["limit"] = limit
        if order:
            kw["order"] = order
        return self.call(model, "search_read", domain, **kw)

    def read(self, model, ids, fields):
        return self.call(model, "read", ids, fields=fields)

    def create(self, model, values):
        return self.call(model, "create", values)

    def write(self, model, ids, values):
        return self.call(model, "write", ids, values)
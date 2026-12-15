"""VAAHINI Portal API.  Run from D:\\VAAHINI:
    uvicorn portal.backend.main:app --reload --port 8000
"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.odoo_client import OdooClient

from . import models  # noqa: F401  (registers tables)
from .config import CORS_ORIGINS
from .db import Base, engine
from .routers import activity, approvals, auth, dashboard, inventory, lowstock, purchase
from .security import get_current_user

Base.metadata.create_all(engine)

app = FastAPI(title="VAAHINI Portal API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth, dashboard, purchase, inventory, activity):
    app.include_router(r.router)
    app.include_router(approvals.router)
    app.include_router(lowstock.router)


@app.get("/api/health", tags=["system"])
def health(user=Depends(get_current_user)):
    """Checks the portal API and its connection to Odoo (needs login)."""
    try:
        odoo = OdooClient()
        odoo_status = f"ok (bot uid {odoo.uid}, company {odoo.company_id})"
    except Exception as e:
        odoo_status = f"error: {e}"
    return {"api": "ok", "odoo": odoo_status, "user": user.email, "role": user.role}
"""VAAHINI Portal API.  Run from D:\\VAAHINI:
    uvicorn portal.backend.main:app --reload --port 8000
"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.odoo_client import OdooClient

from . import models  # noqa: F401  (registers tables)
from .config import CORS_ORIGINS
from .db import Base, engine
from .routers import activity, approvals, approval_history, audit, auth, challans, dashboard, inventory, lowstock, notifications, password_reset, products, profile, purchase, requests, reports, settings, triggers, users, vendors
from .security import get_current_user

Base.metadata.create_all(engine)
from sqlalchemy import inspect, text  # noqa: E402

_cols = {c["name"] for c in inspect(engine).get_columns("users")}
with engine.begin() as _conn:
    if "phone" not in _cols:
        _conn.execute(text("ALTER TABLE users ADD COLUMN phone VARCHAR(30) DEFAULT ''"))
    if "avatar" not in _cols:
        _conn.execute(text("ALTER TABLE users ADD COLUMN avatar VARCHAR(64) DEFAULT ''"))

app = FastAPI(title="VAAHINI Portal API", version="0.1.0")
@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth, dashboard, purchase, inventory, activity):
    app.include_router(r.router)
    app.include_router(approvals.router)
    app.include_router(lowstock.router)
    app.include_router(triggers.router)
    app.include_router(notifications.router)
    app.include_router(users.router)
    app.include_router(audit.router)
    app.include_router(profile.router)
    app.include_router(password_reset.router)
    app.include_router(vendors.router)
    app.include_router(products.router)
    app.include_router(requests.router)
    app.include_router(challans.router )
    app.include_router(reports.router)
    app.include_router(approval_history.router)
    app.include_router(settings.router)
from .services import scheduler  # noqa: E402


@app.on_event("startup")
def start_scheduler():
    scheduler.start()


@app.on_event("shutdown")
def stop_scheduler():
    scheduler.stop()


@app.get("/api/health", tags=["system"])
def health(user=Depends(get_current_user)):
    """Checks the portal API and its connection to Odoo (needs login)."""
    try:
        odoo = OdooClient()
        odoo_status = f"ok (bot uid {odoo.uid}, company {odoo.company_id})"
    except Exception as e:
        odoo_status = f"error: {e}"
    return {"api": "ok", "odoo": odoo_status, "user": user.email, "role": user.role}
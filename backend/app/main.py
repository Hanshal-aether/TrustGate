import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import tenancy
from app.db_init import init_db
from app.middleware import guard
from app.routers import signup, login, dashboard, demo, ml, paypal, pilot, sharing as sharing_router

tenancy.startup_checks()
init_db()

app = FastAPI(
    title="TrustGate API",
    description="Account-integrity layer: signup fraud risk scoring + household/session abuse detection.",
    version="0.2.0",
    docs_url=None if tenancy.is_prod() else "/docs",
    redoc_url=None,
    openapi_url=None if tenancy.is_prod() else "/openapi.json",
)

app.middleware("http")(guard)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()],
    allow_credentials=False,           # we authenticate with headers, never cookies
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key", "X-Admin-Token", "X-Tenant-Id"],
)

for r in (signup.router, login.router, dashboard.router, demo.router, ml.router, paypal.router,
          sharing_router.router, pilot.router, pilot.admin_router):
    app.include_router(r)


@app.get("/")
def root():
    return {"status": "ok", "service": "TrustGate API"}


@app.get("/health")
def health():
    return {"status": "healthy"}

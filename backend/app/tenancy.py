"""
Multi-tenancy, authentication and safety checks.

Layers (outermost first):
 1. Auth      X-API-Key  -> a tenant (customer backend calls).  X-Admin-Token -> our console/operators.
 2. App scope Every ORM query on a TenantOwned table is filtered by session.info["tenant_id"]; every insert gets it filled.
              Inserting a row that names another tenant raises. (event hooks below)
 3. Database  On Postgres, row-level security repeats the same rule inside the database (see migrations).
              It only protects if the app connects as a NON-superuser role (scripts/create_app_role.sql).

TRUSTGATE_ENV=dev (default) keeps the hackathon behaviour: no key needed, everything is the "demo" tenant.
TRUSTGATE_ENV=production requires keys, closes the demo routes and refuses to start with unsafe settings.
"""
import hashlib
import hmac
import os
import secrets

from fastapi import Depends, HTTPException, Request
from sqlalchemy import event, text
from sqlalchemy.orm import Session, with_loader_criteria

from app.database import SessionLocal, engine
from app.models import TenantOwned
from app.tenant_models import ApiKey, Tenant, DEMO_TENANT_ID


def is_prod() -> bool:
    return os.getenv("TRUSTGATE_ENV", "dev").lower() == "production"


def demo_enabled() -> bool:
    return (not is_prod()) or os.getenv("ENABLE_DEMO", "").lower() == "true"


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def new_api_key() -> str:
    return "tg_live_" + secrets.token_urlsafe(32)


def startup_checks() -> None:
    """Refuse to boot a production instance that is obviously unsafe."""
    if not is_prod():
        return
    problems = []
    if len(os.getenv("ADMIN_TOKEN", "")) < 24:
        problems.append("ADMIN_TOKEN must be set and at least 24 characters")
    origins = os.getenv("CORS_ORIGINS", "")
    if not origins or "*" in origins:
        problems.append("CORS_ORIGINS must list your real site(s), not * or empty")
    if os.getenv("DATABASE_URL", "sqlite").startswith("sqlite"):
        problems.append("DATABASE_URL must be Postgres in production")
    if problems:
        raise RuntimeError("Unsafe production config: " + "; ".join(problems))


# ---------------------------------------------------------------- auth
class Auth:
    def __init__(self, kind: str, tenant_id: str, shadow: bool = False):
        self.kind, self.tenant_id, self.shadow = kind, tenant_id, shadow  # kind: customer | admin | demo


def get_auth(request: Request) -> Auth:
    path = request.url.path
    api_key = request.headers.get("x-api-key")
    admin = request.headers.get("x-admin-token")

    # demo SaaS routes (CloudNotes, simulators, PayPal callbacks) always run as the demo tenant
    if path.startswith(("/api/demo", "/api/paypal")):
        if not demo_enabled():
            raise HTTPException(404, "Not found")
        return Auth("demo", DEMO_TENANT_ID)

    if admin:
        expected = os.getenv("ADMIN_TOKEN", "")
        if not expected or not hmac.compare_digest(admin, expected):
            raise HTTPException(401, "Invalid admin token")
        tid = request.headers.get("x-tenant-id") or DEMO_TENANT_ID
        with admin_session() as s:
            if not s.get(Tenant, tid):
                raise HTTPException(404, "Unknown tenant")
        return Auth("admin", tid)

    if api_key:
        with admin_session() as s:
            row = s.query(ApiKey).filter(ApiKey.key_hash == hash_key(api_key), ApiKey.revoked_at.is_(None)).first()
            t = s.get(Tenant, row.tenant_id) if row else None
            if not row or not t or not t.active:
                raise HTTPException(401, "Invalid API key")
            return Auth("customer", t.id, shadow=bool(t.shadow_mode))

    if not is_prod():
        with admin_session() as s:
            t = s.get(Tenant, DEMO_TENANT_ID)
        return Auth("demo", DEMO_TENANT_ID, shadow=bool(t.shadow_mode) if t else False)
    raise HTTPException(401, "Missing API key")


def require_admin(auth: Auth = Depends(get_auth)) -> Auth:
    if is_prod() and auth.kind != "admin":
        raise HTTPException(403, "Admin token required")
    return auth


def require_customer(auth: Auth = Depends(get_auth)) -> Auth:
    if auth.kind == "admin":
        raise HTTPException(403, "Use a customer API key for this endpoint")
    return auth


def get_db(auth: Auth = Depends(get_auth)):
    db = SessionLocal()
    db.info["tenant_id"] = auth.tenant_id
    db.info["auth"] = auth
    try:
        yield db
    finally:
        db.close()


def tenant_session(tenant_id: str) -> Session:
    """For CLI/background jobs: a session pinned to one tenant."""
    db = SessionLocal()
    db.info["tenant_id"] = tenant_id
    return db


def admin_session() -> Session:
    """Sees global tables only meaningfully (tenants, keys). Customer tables need tenant_session()."""
    db = SessionLocal()
    db.info["unscoped"] = True
    return db


# ---------------------------------------------------------------- session hooks
def _tid(session: Session):
    tid = session.info.get("tenant_id")
    if tid:
        return tid
    if session.info.get("unscoped"):
        return None
    if is_prod():
        raise RuntimeError("Database session has no tenant. Refusing to touch customer data.")
    return DEMO_TENANT_ID


@event.listens_for(Session, "do_orm_execute")
def _scope_queries(state):
    if state.is_column_load or not (state.is_select or state.is_update or state.is_delete):
        return
    tid = _tid(state.session)
    if tid is None:
        return
    state.statement = state.statement.options(
        with_loader_criteria(TenantOwned, lambda cls: cls.tenant_id == tid, include_aliases=True)
    )


@event.listens_for(Session, "before_flush")
def _fill_and_check(session, flush_context, instances):
    tid = _tid(session)
    for obj in list(session.new):
        if isinstance(obj, TenantOwned):
            if obj.tenant_id is None:
                if tid is None:
                    raise RuntimeError("Cannot insert customer data without a tenant")
                obj.tenant_id = tid
            elif tid is not None and obj.tenant_id != tid:
                raise PermissionError("Cross-tenant write refused")


@event.listens_for(Session, "after_begin")
def _set_rls_tenant(session, transaction, connection):
    """Postgres row-level security reads this setting. It is transaction-local, so pooled connections never leak it."""
    if connection.dialect.name != "postgresql":
        return
    tid = _tid(session) or ""
    connection.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tid})

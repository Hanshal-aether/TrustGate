import hashlib

from sqlalchemy.orm import Session

from app.tenant_models import AuditLog


def short_hash(value: str) -> str:
    """Stable, non-reversible reference to an email so the audit log never holds the address itself."""
    return hashlib.sha256(value.strip().lower().encode()).hexdigest()[:12]


def audit(db: Session, actor: str, action: str, detail: dict | None = None, tenant_id: str | None = None) -> None:
    db.add(AuditLog(tenant_id=tenant_id or db.info.get("tenant_id"), actor=actor, action=action, detail=detail or {}))

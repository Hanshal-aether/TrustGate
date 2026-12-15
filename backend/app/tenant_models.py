"""Tables that describe the customers themselves. These are NOT tenant-filtered (they are the filter)."""
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Boolean, Integer, DateTime, JSON, ForeignKey

from app.database import Base
from app.models import TenantOwned, uuid7_str

DEMO_TENANT_ID = "demo"


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex[:16])
    name = Column(String, nullable=False)
    shadow_mode = Column(Boolean, default=True)      # True = watch only: customer always gets "allow" + would_have
    retention_days = Column(Integer, default=90)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ApiKey(Base):
    """Only the SHA-256 of the key is stored. The plain key is shown once at creation and cannot be recovered."""
    __tablename__ = "api_keys"
    id = Column(String, primary_key=True, default=uuid7_str)
    tenant_id = Column(String, ForeignKey("tenants.id"), index=True, nullable=False)
    key_hash = Column(String, unique=True, index=True, nullable=False)
    prefix = Column(String, nullable=False)
    label = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    revoked_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    """Append-only record of human/admin actions. Never stores raw emails (only a short hash)."""
    __tablename__ = "audit_log"
    id = Column(String, primary_key=True, default=uuid7_str)
    tenant_id = Column(String, index=True, nullable=True)
    actor = Column(String)
    action = Column(String, index=True)
    detail = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class Outcome(TenantOwned, Base):
    """What the customer later learned about a signup (fraud, legit, chargeback...). Powers the pilot report."""
    __tablename__ = "outcomes"
    id = Column(String, primary_key=True, default=uuid7_str)
    signup_event_id = Column(String, index=True, nullable=False)
    label = Column(String, nullable=False)          # fraud | legit
    note = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

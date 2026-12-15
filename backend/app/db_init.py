"""Create or upgrade the schema, then make sure the demo tenant exists."""
import os

from alembic import command
from alembic.config import Config

from app.database import Base, engine, DATABASE_URL, SessionLocal
from app import models, paypal_models, sharing_models, tenant_models  # noqa: F401  (register tables)
from app.tenant_models import Tenant, DEMO_TENANT_ID

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def alembic_config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", os.path.join(BASE_DIR, "migrations"))
    return cfg


def init_db() -> None:
    if DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)          # dev / tests: instant, no migration history
    else:
        command.upgrade(alembic_config(), "head")      # Postgres: always through migrations
    with SessionLocal() as s:
        s.info["unscoped"] = True
        if not s.get(Tenant, DEMO_TENANT_ID):
            s.add(Tenant(id=DEMO_TENANT_ID, name="Demo (hackathon CloudNotes)", shadow_mode=False, retention_days=30))
            s.commit()

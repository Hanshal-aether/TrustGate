import os

from alembic import context
from sqlalchemy import create_engine

from app.database import Base, engine
from app import models, paypal_models, sharing_models, tenant_models  # noqa: F401

target_metadata = Base.metadata


def run_migrations_online():
    # Schema changes need more rights than the day-to-day app role has, so they may use their own URL.
    url = os.getenv("MIGRATE_DATABASE_URL")
    eng = create_engine(url) if url else engine
    with eng.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()

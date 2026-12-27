"""SQLAlchemy engine and session management (SQLite locally, PostgreSQL-ready)."""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

is_sqlite = settings.DATABASE_URL.startswith("sqlite")

engine_kwargs = {"pool_pre_ping": True}
if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.DATABASE_URL, **engine_kwargs)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    if is_sqlite:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_schema():
    """Idempotently add Phase 2 columns to existing Phase 1 SQLite/PostgreSQL tables."""
    from sqlalchemy import text

    alter_statements = [
        ("materials", "unit_cost_inr", "ALTER TABLE materials ADD COLUMN unit_cost_inr FLOAT NOT NULL DEFAULT 0.0"),
        ("material_batches", "stage", "ALTER TABLE material_batches ADD COLUMN stage VARCHAR(40) NOT NULL DEFAULT 'raw'"),
        ("material_batches", "owner_type", "ALTER TABLE material_batches ADD COLUMN owner_type VARCHAR(20) NOT NULL DEFAULT 'workshop'"),
        ("material_batches", "owner_name", "ALTER TABLE material_batches ADD COLUMN owner_name VARCHAR(160)"),
        ("conversion_rules", "source_or_approval", "ALTER TABLE conversion_rules ADD COLUMN source_or_approval VARCHAR(160) DEFAULT 'Workshop Engineering Spec'"),
        ("challans", "qr_expires_at", "ALTER TABLE challans ADD COLUMN qr_expires_at DATETIME"),
    ]
    with engine.begin() as conn:
        if is_sqlite:
            for table, col, ddl in alter_statements:
                cols = [row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()]
                if col not in cols:
                    conn.execute(text(ddl))
        else:
            for _table, _col, ddl in alter_statements:
                try:
                    conn.execute(text(ddl))
                except Exception:
                    pass


def init_db():
    """Create all tables if they do not exist and apply non-destructive Phase 2 migrations."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    migrate_schema()

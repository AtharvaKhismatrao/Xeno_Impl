"""Database engine/session setup (SQLAlchemy 2.0)."""
from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings

_url = settings.resolved_database_url
# check_same_thread=False: background tasks run in a threadpool.
# timeout: wait for the write lock instead of failing fast under concurrent jobs.
_connect_args = {"check_same_thread": False, "timeout": 30} if _url.startswith("sqlite") else {}

engine = create_engine(_url, connect_args=_connect_args, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    """FastAPI dependency yielding a scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (register mappers)
    Base.metadata.create_all(bind=engine)
    _migrate_jobs_table()


def _migrate_jobs_table() -> None:
    """Apply lightweight schema fixes for existing SQLite demo databases.

    The bundled app uses ``create_all`` for zero-config startup, but that does
    not add new columns to an already-created SQLite table. This migration keeps
    the demo working when the local database predates ``column_map_json``.
    """
    if not _url.startswith("sqlite"):
        return

    with engine.begin() as conn:
        existing_columns = {
            row[1] for row in conn.execute(text("PRAGMA table_info(jobs)")).fetchall()
        }
        if "column_map_json" not in existing_columns:
            conn.execute(text("ALTER TABLE jobs ADD COLUMN column_map_json TEXT"))

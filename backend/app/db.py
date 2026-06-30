"""Database layer (SQLAlchemy).

A single engine/session factory backed by `DATABASE_URL`. Defaults to a local
SQLite file for zero-config development; point `DATABASE_URL` at PostgreSQL
(``postgresql+psycopg://...``) for production — no code changes required.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def _ensure_sqlite_dir(url: str) -> None:
    """Create the parent directory for a file-based SQLite database."""

    prefix = "sqlite:///"
    if url.startswith(prefix):
        path = url[len(prefix):]
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)


def get_engine():
    """Return a process-wide SQLAlchemy engine, creating it (and tables) on first use."""

    global _engine, _SessionLocal
    if _engine is None:
        url = get_settings().database_url
        _ensure_sqlite_dir(url)
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args, future=True)
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
        # Create tables eagerly so the API works even if lifespan didn't run
        # (e.g. TestClient without a context manager).
        from app.models import db_models  # noqa: F401

        Base.metadata.create_all(bind=_engine)
    return _engine


def init_db() -> None:
    """Create all tables. Safe to call repeatedly."""

    from app.models import db_models  # noqa: F401

    Base.metadata.create_all(bind=get_engine())


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a database session."""

    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()

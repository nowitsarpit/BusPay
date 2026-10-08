"""
Async SQLAlchemy 2.x database engine and session factory.

Design notes:
- Uses asyncpg driver for genuine async I/O on every DB operation.
- Engine is created once at startup and reused across requests.
- Each HTTP request receives its own AsyncSession via FastAPI dependency
  injection; the session is guaranteed to be closed after the request even
  if an exception occurs.
- DeclarativeBase is defined here so that every model that imports Base
  automatically registers its metadata with the same MetaData object, which
  Alembic reads during migration generation.
"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """
    Shared declarative base for all ORM models.

    All SQLAlchemy models must inherit from this class so that:
    - Their table metadata is registered with a single MetaData instance.
    - Alembic autogenerate can discover all tables.
    """


def build_engine(database_url: str | None = None) -> AsyncEngine:
    """
    Construct and return an async SQLAlchemy engine.

    Accepts an optional ``database_url`` override to simplify test isolation
    (tests can pass a separate test-database URL without mutating global state).
    """
    settings = get_settings()
    url = database_url or settings.database_url

    return create_async_engine(
        url,
        echo=settings.APP_DEBUG,  # Log SQL only in debug mode — never in production
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_pre_ping=True,  # Detect stale connections before checkout
    )


# ---------------------------------------------------------------------------
# Module-level singletons — created once when the module is first imported.
# Tests that need isolation should create their own engine and session factory.
# ---------------------------------------------------------------------------

engine: AsyncEngine = build_engine()

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Prevents lazy-load after commit inside async context
    autocommit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncSession:  # type: ignore[return]
    """
    FastAPI dependency that yields a database session per request.

    Usage::

        @router.get("/example")
        async def example(db: AsyncSession = Depends(get_db_session)):
            ...

    The session is always closed in the finally block, even on exception.
    Callers are responsible for committing; uncaught exceptions roll back
    automatically when the session closes.
    """
    async with AsyncSessionFactory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_connectivity() -> bool:
    """
    Perform a lightweight connectivity check against PostgreSQL.

    Returns True if the database is reachable, False otherwise.
    Used exclusively by the readiness endpoint — not for request handling.
    """
    from sqlalchemy import text

    try:
        async with AsyncSessionFactory() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # noqa: BLE001 — connectivity probe must not raise
        logger.warning("Database connectivity check failed: %s", exc)
        return False

"""
Pytest configuration and shared fixtures for the BusPay test suite.

Design decisions:
- In-memory SQLite async engine (via aiosqlite) for fast, isolated, deterministic unit/integration testing.
- Tables are created fresh for each test and dropped afterwards.
- FastAPI dependency override connects get_db_session to the isolated test session.
- External infrastructure probes (DB ping, Redis ping, Redis client lifecycle) are mocked to allow standalone test execution.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

import app.models  # Ensure all models are registered with Base.metadata
from app.core.config import get_settings
from app.core.database import Base, get_db_session
from app.main import app

# Shared test engine
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session", autouse=True)
def clear_settings_cache() -> None:
    """Clear the lru_cache on Settings so tests start with a clean slate."""
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create an in-memory async SQLite engine with tables created."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Yield an isolated AsyncSession bound to the in-memory test database."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(test_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    """
    Async HTTP test client for the FastAPI application.
    Overrides get_db_session dependency to use the isolated test engine.
    """
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    app.dependency_overrides[get_db_session] = override_get_db_session

    with (
        patch(
            "app.core.database.check_database_connectivity",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch(
            "app.core.redis_client.check_redis_connectivity",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch(
            "app.core.redis_client.init_redis",
            new_callable=AsyncMock,
        ),
        patch(
            "app.core.redis_client.close_redis",
            new_callable=AsyncMock,
        ),
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac

    app.dependency_overrides.clear()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: marks tests that require live external infrastructure "
        "(PostgreSQL, Redis). Excluded from the default test run.",
    )

"""
Tests for health and readiness endpoints.

Sprint 1 scope: verifies that the application starts correctly and that
the /health and /ready endpoints behave as specified for both the happy
path (all dependencies reachable) and degraded states (individual
dependencies unreachable).
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import app


# ---------------------------------------------------------------------------
# /health endpoint tests
# ---------------------------------------------------------------------------


class TestHealthEndpoint:
    """Tests for GET /api/v1/health (liveness probe)."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, client: AsyncClient) -> None:
        """Health endpoint must return HTTP 200."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_response_structure(self, client: AsyncClient) -> None:
        """Health response must contain required fields with correct types."""
        response = await client.get("/api/v1/health")
        body = response.json()

        assert body["status"] == "ok"
        assert isinstance(body["app"], str)
        assert isinstance(body["version"], str)
        assert isinstance(body["environment"], str)
        assert isinstance(body["uptime_seconds"], (int, float))
        assert body["uptime_seconds"] >= 0

    @pytest.mark.asyncio
    async def test_health_app_name_matches_config(self, client: AsyncClient) -> None:
        """Health response must reflect the configured application name."""
        response = await client.get("/api/v1/health")
        body = response.json()
        settings = get_settings()
        assert body["app"] == settings.APP_NAME

    @pytest.mark.asyncio
    async def test_health_version_matches_config(self, client: AsyncClient) -> None:
        """Health response must reflect the configured application version."""
        response = await client.get("/api/v1/health")
        body = response.json()
        settings = get_settings()
        assert body["version"] == settings.APP_VERSION


# ---------------------------------------------------------------------------
# /ready endpoint tests
# ---------------------------------------------------------------------------


class TestReadinessEndpoint:
    """Tests for GET /api/v1/ready (readiness probe)."""

    @pytest.mark.asyncio
    async def test_ready_returns_200_when_all_dependencies_up(
        self, client: AsyncClient
    ) -> None:
        """
        Readiness endpoint must return 200 when both PostgreSQL and Redis
        are reachable.
        """
        with (
            patch(
                "app.api.v1.endpoints.health.check_database_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
            patch(
                "app.api.v1.endpoints.health.check_redis_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
        ):
            response = await client.get("/api/v1/ready")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ready"
        assert body["dependencies"]["postgresql"] == "ok"
        assert body["dependencies"]["redis"] == "ok"

    @pytest.mark.asyncio
    async def test_ready_returns_503_when_database_down(
        self, client: AsyncClient
    ) -> None:
        """
        Readiness endpoint must return 503 when PostgreSQL is unreachable,
        even if Redis is up.
        """
        with (
            patch(
                "app.api.v1.endpoints.health.check_database_connectivity",
                new_callable=AsyncMock,
                return_value=False,
            ),
            patch(
                "app.api.v1.endpoints.health.check_redis_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
        ):
            response = await client.get("/api/v1/ready")

        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "not_ready"
        assert body["dependencies"]["postgresql"] == "unreachable"
        assert body["dependencies"]["redis"] == "ok"

    @pytest.mark.asyncio
    async def test_ready_returns_503_when_redis_down(
        self, client: AsyncClient
    ) -> None:
        """
        Readiness endpoint must return 503 when Redis is unreachable,
        even if PostgreSQL is up.
        """
        with (
            patch(
                "app.api.v1.endpoints.health.check_database_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
            patch(
                "app.api.v1.endpoints.health.check_redis_connectivity",
                new_callable=AsyncMock,
                return_value=False,
            ),
        ):
            response = await client.get("/api/v1/ready")

        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "not_ready"
        assert body["dependencies"]["postgresql"] == "ok"
        assert body["dependencies"]["redis"] == "unreachable"

    @pytest.mark.asyncio
    async def test_ready_returns_503_when_both_dependencies_down(
        self, client: AsyncClient
    ) -> None:
        """
        Readiness endpoint must return 503 when both dependencies are down.
        """
        with (
            patch(
                "app.api.v1.endpoints.health.check_database_connectivity",
                new_callable=AsyncMock,
                return_value=False,
            ),
            patch(
                "app.api.v1.endpoints.health.check_redis_connectivity",
                new_callable=AsyncMock,
                return_value=False,
            ),
        ):
            response = await client.get("/api/v1/ready")

        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "not_ready"
        assert body["dependencies"]["postgresql"] == "unreachable"
        assert body["dependencies"]["redis"] == "unreachable"

    @pytest.mark.asyncio
    async def test_ready_response_always_contains_dependency_keys(
        self, client: AsyncClient
    ) -> None:
        """
        The dependencies object must always include both 'postgresql' and
        'redis' keys so that monitoring tools can rely on a stable structure.
        """
        with (
            patch(
                "app.api.v1.endpoints.health.check_database_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
            patch(
                "app.api.v1.endpoints.health.check_redis_connectivity",
                new_callable=AsyncMock,
                return_value=True,
            ),
        ):
            response = await client.get("/api/v1/ready")

        body = response.json()
        assert "postgresql" in body["dependencies"]
        assert "redis" in body["dependencies"]


# ---------------------------------------------------------------------------
# Unknown routes
# ---------------------------------------------------------------------------


class TestUnknownRoutes:
    """Tests that verify the API correctly handles requests to undefined routes."""

    @pytest.mark.asyncio
    async def test_unknown_route_returns_404(self, client: AsyncClient) -> None:
        """Requests to undefined routes must return 404."""
        response = await client.get("/api/v1/nonexistent")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_root_returns_404(self, client: AsyncClient) -> None:
        """Root path should return 404 — no root handler is defined."""
        response = await client.get("/")
        assert response.status_code == 404

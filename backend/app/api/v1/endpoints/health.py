"""
Health and readiness endpoints.

Two distinct endpoints are provided:

/health  — Liveness probe.
    Indicates whether the application process is alive and able to handle
    requests.  Does NOT check external dependencies.  If this fails,
    the container orchestrator should restart the container.

/ready   — Readiness probe.
    Indicates whether the application is ready to serve traffic, meaning
    all required external dependencies (PostgreSQL, Redis) are reachable.
    If this fails, the load balancer should stop sending traffic until
    the application recovers.

This separation follows standard Kubernetes liveness/readiness semantics
and is good practice regardless of the deployment target.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import check_database_connectivity
from app.core.redis_client import check_redis_connectivity

router = APIRouter(tags=["Health"])

# Record when this process started so uptime can be reported.
_PROCESS_START_TIME: float = time.monotonic()


@router.get(
    "/health",
    summary="Liveness probe",
    description=(
        "Returns 200 OK if the application process is running. "
        "Does not check external dependencies."
    ),
    response_description="Application is alive.",
    status_code=status.HTTP_200_OK,
)
async def health() -> dict[str, Any]:
    """
    Liveness check — always returns 200 if the process is up.
    """
    settings = get_settings()
    uptime_seconds = round(time.monotonic() - _PROCESS_START_TIME, 2)

    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "uptime_seconds": uptime_seconds,
    }


@router.get(
    "/ready",
    summary="Readiness probe",
    description=(
        "Returns 200 OK when all required dependencies are reachable. "
        "Returns 503 Service Unavailable if any dependency is down."
    ),
    response_description="Application readiness status.",
)
async def readiness() -> JSONResponse:
    """
    Readiness check — verifies PostgreSQL and Redis connectivity.

    The response body always contains per-dependency status so that
    operators can diagnose which dependency is failing without needing to
    inspect internal logs.
    """
    db_ok = await check_database_connectivity()
    redis_ok = await check_redis_connectivity()

    all_ready = db_ok and redis_ok

    body: dict[str, Any] = {
        "status": "ready" if all_ready else "not_ready",
        "dependencies": {
            "postgresql": "ok" if db_ok else "unreachable",
            "redis": "ok" if redis_ok else "unreachable",
        },
    }

    http_status = (
        status.HTTP_200_OK if all_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    )

    return JSONResponse(content=body, status_code=http_status)

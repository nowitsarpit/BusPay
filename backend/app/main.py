"""
BusPay FastAPI application entry point.

Responsibilities of this module:
- Create and configure the FastAPI application instance.
- Register the application lifespan (startup/shutdown hooks).
- Mount the versioned API router.
- Configure structured logging.
- Define application-level exception handlers.

This module deliberately stays thin.  Business logic, database models, and
service implementations belong in their respective packages.
"""

from __future__ import annotations

import logging
import logging.config
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from app.core.redis_client import close_redis, init_redis

settings = get_settings()


# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
# Configured before the FastAPI app is created so that startup log messages
# are captured with the correct format.

LOGGING_CONFIG: dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": (
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
            ),
            "datefmt": "%Y-%m-%dT%H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "stream": "ext://sys.stdout",
        },
    },
    "root": {
        "level": settings.LOG_LEVEL,
        "handlers": ["console"],
    },
    # Quieten noisy third-party loggers in non-debug mode.
    "loggers": {
        "uvicorn.access": {
            "level": "INFO" if settings.APP_ENV != "development" else "DEBUG",
            "handlers": ["console"],
            "propagate": False,
        },
        "sqlalchemy.engine": {
            "level": "DEBUG" if settings.APP_DEBUG else "WARNING",
            "handlers": ["console"],
            "propagate": False,
        },
    },
}

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Application lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage startup and shutdown of application-level resources.

    Resources initialised here:
    - Redis client (connection pool opened on startup, closed on shutdown)

    Database engine is constructed at module import time in database.py and
    its connection pool is managed by SQLAlchemy's internal pool logic.
    The pool is pre-pinged on each checkout (pool_pre_ping=True) so no
    explicit startup probe is needed here.
    """
    logger.info(
        "Starting %s v%s [env=%s]",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
    )

    # -- Startup --
    await init_redis()
    logger.info("Application startup complete.")

    yield  # Application is running; handle requests here.

    # -- Shutdown --
    logger.info("Shutting down application...")
    await close_redis()
    logger.info("Application shutdown complete.")


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------


def create_application() -> FastAPI:
    """
    Application factory.

    Using a factory function (rather than a module-level instance) makes the
    application easier to instantiate in different configurations for testing.
    """
    _settings = get_settings()

    app = FastAPI(
        title=_settings.APP_NAME,
        version=_settings.APP_VERSION,
        description=(
            "BusPay — Location-Aware QR-Based Self-Ticketing "
            "and Real-Time Bus Transit Management System."
        ),
        docs_url="/docs" if _settings.APP_ENV != "production" else None,
        redoc_url="/redoc" if _settings.APP_ENV != "production" else None,
        openapi_url="/openapi.json" if _settings.APP_ENV != "production" else None,
        lifespan=lifespan,
    )

    # Mount versioned API router
    app.include_router(v1_router, prefix=_settings.API_V1_PREFIX)

    # -------------------------------------------------------------------
    # Global exception handlers
    # -------------------------------------------------------------------

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """
        Catch-all handler for unexpected errors.

        Returns a generic 500 response so that internal stack traces and
        implementation details are never leaked to callers.
        Logs the exception with full traceback for internal diagnosis.
        """
        logger.exception(
            "Unhandled exception on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected error occurred. Please try again later."},
        )

    return app


app: FastAPI = create_application()

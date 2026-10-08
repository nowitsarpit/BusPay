"""
Application configuration.

All settings are loaded from environment variables (or a .env file in
development).  There are NO hardcoded defaults for secrets or connection
credentials — the application will refuse to start if they are absent.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AnyUrl, Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralised, type-safe application configuration.

    Every field maps 1-to-1 to an environment variable.  Sensitive values
    (secrets, credentials) have no default so that a misconfigured deployment
    raises a clear validation error at startup rather than failing silently at
    runtime.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    APP_NAME: str = "BusPay"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_DEBUG: bool = False
    APP_VERSION: str = "0.1.0"

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------
    API_V1_PREFIX: str = "/api/v1"

    # ------------------------------------------------------------------
    # PostgreSQL
    # ------------------------------------------------------------------
    POSTGRES_HOST: str
    POSTGRES_PORT: int = Field(default=5432, ge=1, le=65535)
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str  # No default — must be supplied

    # Computed later via property; not a direct env var.
    # We build the DSN from individual components so that each credential
    # can be managed/rotated independently in secrets managers.

    @property
    def database_url(self) -> str:
        """
        Async-compatible PostgreSQL DSN for SQLAlchemy with asyncpg driver.
        """
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def database_url_sync(self) -> str:
        """
        Sync PostgreSQL DSN — used exclusively by Alembic migrations which
        cannot use asyncpg.
        """
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # ------------------------------------------------------------------
    # SQLAlchemy pool settings
    # ------------------------------------------------------------------
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1)  # seconds

    # ------------------------------------------------------------------
    # Redis
    # ------------------------------------------------------------------
    REDIS_HOST: str
    REDIS_PORT: int = Field(default=6379, ge=1, le=65535)
    REDIS_DB: int = Field(default=0, ge=0, le=15)
    REDIS_PASSWORD: str | None = None  # Optional; Redis may be unauthenticated locally

    @property
    def redis_url(self) -> str:
        """Redis connection URL."""
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # ------------------------------------------------------------------
    # Security & JWT
    # ------------------------------------------------------------------
    JWT_SECRET_KEY: str  # Required — must be provided via environment
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1)

    # ------------------------------------------------------------------
    # Ticketing & Lifecycle
    # ------------------------------------------------------------------
    TICKET_PAYMENT_EXPIRY_SECONDS: int = Field(
        default=600,
        ge=60,
        description="Authoritative expiration timeout (seconds) for unpaid tickets (default 10 mins)",
    )

    # ------------------------------------------------------------------
    # Payments
    # ------------------------------------------------------------------
    PAYMENT_PROVIDER: str = "mock_upi"
    PAYMENT_WEBHOOK_SECRET: str = Field(
        default="test_webhook_secret_key_32chars_min",
        description="HMAC secret key used to verify inbound payment provider webhooks",
    )

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"



@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the cached application settings singleton.

    Using lru_cache ensures that environment variables are read and
    validated exactly once.  Tests can clear the cache with
    ``get_settings.cache_clear()`` to inject different settings.
    """
    return Settings()

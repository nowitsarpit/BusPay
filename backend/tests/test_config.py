"""
Tests for application configuration loading.

Verifies that the Settings class enforces required fields and that
optional fields have correct defaults.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings


class TestSettingsDefaults:
    """Verify that optional settings have correct default values."""

    def test_settings_loads_from_environment(self) -> None:
        """Settings must successfully load when all required fields are set."""
        settings = get_settings()
        assert settings.APP_NAME == "BusPay"

    def test_api_v1_prefix_default(self) -> None:
        """API v1 prefix must default to /api/v1."""
        settings = get_settings()
        assert settings.API_V1_PREFIX == "/api/v1"

    def test_postgres_port_default(self) -> None:
        """PostgreSQL port must default to 5432."""
        settings = get_settings()
        assert settings.POSTGRES_PORT == 5432

    def test_redis_port_default(self) -> None:
        """Redis port must default to 6379."""
        settings = get_settings()
        assert settings.REDIS_PORT == 6379

    def test_database_url_contains_asyncpg(self) -> None:
        """The async database URL must use the asyncpg driver."""
        settings = get_settings()
        assert "postgresql+asyncpg" in settings.database_url

    def test_database_url_sync_contains_psycopg2(self) -> None:
        """The sync database URL must use the psycopg2 driver for Alembic."""
        settings = get_settings()
        assert "postgresql+psycopg2" in settings.database_url_sync

    def test_redis_url_format(self) -> None:
        """Redis URL must begin with redis://."""
        settings = get_settings()
        assert settings.redis_url.startswith("redis://")


class TestSettingsValidation:
    """Verify that invalid configuration is rejected at startup."""

    def test_missing_required_postgres_fields_raises(self) -> None:
        """
        Instantiating Settings without required PostgreSQL fields must
        raise ValidationError, ensuring misconfigured deployments fail fast.
        """
        with pytest.raises(ValidationError) as exc_info:
            Settings(
                _env_file=None,
                REDIS_HOST="localhost",
                # Missing: POSTGRES_HOST, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
            )
        errors = exc_info.value.errors()
        error_fields = {e["loc"][0] for e in errors}
        assert "POSTGRES_HOST" in error_fields
        assert "POSTGRES_DB" in error_fields
        assert "POSTGRES_USER" in error_fields
        assert "POSTGRES_PASSWORD" in error_fields

    def test_missing_required_redis_host_raises(self) -> None:
        """
        Instantiating Settings without REDIS_HOST must raise ValidationError.
        """
        with pytest.raises(ValidationError) as exc_info:
            Settings(
                _env_file=None,
                POSTGRES_HOST="localhost",
                POSTGRES_DB="buspay",
                POSTGRES_USER="buspay",
                POSTGRES_PASSWORD="secret",
                JWT_SECRET_KEY="test_secret",
                # Missing: REDIS_HOST
            )
        errors = exc_info.value.errors()
        error_fields = {e["loc"][0] for e in errors}
        assert "REDIS_HOST" in error_fields

    def test_missing_required_jwt_secret_raises(self) -> None:
        """
        Instantiating Settings without JWT_SECRET_KEY must raise ValidationError.
        """
        with pytest.raises(ValidationError) as exc_info:
            Settings(
                _env_file=None,
                POSTGRES_HOST="localhost",
                POSTGRES_DB="buspay",
                POSTGRES_USER="buspay",
                POSTGRES_PASSWORD="secret",
                REDIS_HOST="localhost",
                # Missing: JWT_SECRET_KEY
            )
        errors = exc_info.value.errors()
        error_fields = {e["loc"][0] for e in errors}
        assert "JWT_SECRET_KEY" in error_fields

    def test_invalid_app_env_raises(self) -> None:
        """APP_ENV must only accept: development, staging, production."""
        with pytest.raises(ValidationError):
            Settings(
                POSTGRES_HOST="localhost",
                POSTGRES_DB="buspay",
                POSTGRES_USER="buspay",
                POSTGRES_PASSWORD="secret",
                REDIS_HOST="localhost",
                JWT_SECRET_KEY="test_secret",
                APP_ENV="invalid_env",
            )

    def test_db_pool_size_must_be_positive(self) -> None:
        """DB_POOL_SIZE must be >= 1."""
        with pytest.raises(ValidationError):
            Settings(
                POSTGRES_HOST="localhost",
                POSTGRES_DB="buspay",
                POSTGRES_USER="buspay",
                POSTGRES_PASSWORD="secret",
                REDIS_HOST="localhost",
                JWT_SECRET_KEY="test_secret",
                DB_POOL_SIZE=0,
            )


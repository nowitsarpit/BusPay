"""
Alembic environment configuration.

This file is executed by Alembic for both online (--sql=False) and offline
(--sql=True) migration modes.

Key design decisions:
- Uses psycopg2 (sync) driver for Alembic, NOT asyncpg.
  Alembic's migration runner is synchronous; asyncpg is async-only and
  cannot be used here without an async wrapper.  The sync DSN comes from
  Settings.database_url_sync which uses postgresql+psycopg2.
- target_metadata is set to Base.metadata so that Alembic autogenerate
  can detect all model changes automatically.
- Models must be imported here (or from a central models/__init__.py)
  so that their table definitions are registered with Base.metadata before
  Alembic inspects it.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# ---------------------------------------------------------------------------
# Path setup — ensure 'app.*' imports resolve when running:
#   alembic -c backend/alembic.ini upgrade head
# from the project root.
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.config import get_settings  # noqa: E402 — after sys.path patch
from app.core.database import Base  # noqa: E402

# ---------------------------------------------------------------------------
# Import all models so their table metadata is registered with Base.metadata.
# ---------------------------------------------------------------------------
import app.models  # noqa: F401


# ---------------------------------------------------------------------------
# Alembic Config object
# ---------------------------------------------------------------------------
config = context.config

# Configure Python logging from the alembic.ini [loggers] section.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set the SQLAlchemy URL from application settings rather than alembic.ini,
# so credentials are never stored in source-controlled config files.
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url_sync)

# Provide all model metadata to Alembic for autogenerate support.
target_metadata = Base.metadata


# ---------------------------------------------------------------------------
# Migration runners
# ---------------------------------------------------------------------------


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    Generates SQL statements without connecting to the database.
    Useful for reviewing the SQL that will be applied or for applying
    migrations in environments where direct DB access is restricted.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    Connects to the database and applies migrations directly.
    Uses a NullPool to avoid connection pool interference during migrations
    (migrations run once, not repeatedly).
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

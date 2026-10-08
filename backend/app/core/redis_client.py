"""
Redis async client initialisation and connectivity check.

Design notes:
- Uses ``redis.asyncio`` (the official async interface bundled with redis-py).
- hiredis is listed as a dependency for faster response parsing.
- The client is created lazily on first access and reused across requests
  through the application lifespan (set up in main.py).
- Redis is treated as optional infrastructure: a failed Redis check marks
  the application as NOT ready, but the pattern makes the dependency
  explicit and testable.
- Credentials are never embedded here — they come from Settings.
"""

from __future__ import annotations

import logging

import redis.asyncio as aioredis
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Module-level client — initialised during application startup.
# Never access directly from outside this module; use get_redis_client().
_redis_client: Redis | None = None


def create_redis_client() -> Redis:
    """
    Instantiate and return a Redis async client from application settings.

    Connection is lazy — no actual socket is opened until the first command.
    """
    settings = get_settings()
    client: Redis = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
        retry_on_timeout=True,
        health_check_interval=30,
    )
    return client


async def init_redis() -> None:
    """
    Initialise the module-level Redis client.

    Called once during application startup (lifespan).
    """
    global _redis_client  # noqa: PLW0603 — intentional module-level singleton
    _redis_client = create_redis_client()
    logger.info("Redis client initialised.")


async def close_redis() -> None:
    """
    Close the module-level Redis client connection pool.

    Called once during application shutdown (lifespan).
    """
    global _redis_client  # noqa: PLW0603
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("Redis client closed.")


def get_redis_client() -> Redis:
    """
    Return the active Redis client.

    Raises RuntimeError if called before ``init_redis()``.
    This is a deliberate fail-fast: callers should never encounter a None
    client silently.
    """
    if _redis_client is None:
        raise RuntimeError(
            "Redis client has not been initialised. "
            "Ensure init_redis() is called during application startup."
        )
    return _redis_client


async def check_redis_connectivity() -> bool:
    """
    Perform a PING against Redis to verify connectivity.

    Returns True if Redis responds, False otherwise.
    Used exclusively by the readiness endpoint.
    """
    try:
        client = get_redis_client()
        response = await client.ping()
        return response is True
    except (RedisError, RuntimeError) as exc:
        logger.warning("Redis connectivity check failed: %s", exc)
        return False

"""
Core security utilities: Argon2id password hashing and JWT token processing.

Design decisions:
- Password hashing uses Argon2id (memory-hard, resistant to GPU/ASIC attacks).
- Argon2id PasswordHasher parameters adhere to OWASP recommendations:
  m=65536 (64 MiB), t=2 iterations, p=1 parallelism.
- JWT encoding and decoding uses PyJWT with explicit algorithm enforcement.
- Secrets are never hardcoded and are read strictly from Settings.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

from app.core.config import get_settings

# Argon2id password hasher with OWASP-recommended parameters
_ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plaintext password against an Argon2id hash.
    Returns True if valid, False otherwise.
    Never raises on mismatch.
    """
    try:
        return _ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError):
        return False


def create_access_token(
    user_id: str,
    role: str,
    email: str,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Generate a signed short-lived JWT access token.
    Contains subject (user_id), role, email, and explicit type 'access'.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = now + delta

    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "email": email,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(
    user_id: str,
    jti: str,
    family_id: str,
    expires_delta: timedelta | None = None,
) -> tuple[str, datetime]:
    """
    Generate a signed refresh token and return the token string and expiration timestamp.
    Contains subject (user_id), jti, family_id, and explicit type 'refresh'.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    expire = now + delta

    payload: dict[str, Any] = {
        "sub": user_id,
        "jti": jti,
        "family_id": family_id,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token, expire


def decode_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT token.
    Raises jwt.PyJWTError subclasses on invalid, malformed, or expired tokens.
    """
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "type"]},
    )

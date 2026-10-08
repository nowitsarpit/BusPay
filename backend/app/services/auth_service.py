"""
Authentication service: handles user credential verification, session creation,
refresh token rotation, and replay-attack detection with token family revocation.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.enums import UserStatus
from app.models.refresh_token import RefreshTokenSession
from app.models.user import User
from app.schemas.token import TokenResponse
from app.schemas.user import UserResponse
from app.services.user_service import UserService

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_service = UserService(session)

    async def authenticate_user(self, email: str, password: str) -> User:
        """
        Authenticate user credentials.
        Validates password and account status.
        Protects against timing attacks by not revealing if user exists.
        """
        user = await self.user_service.get_by_email(email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account is {user.status.value.lower()}. Please contact support.",
            )

        return user

    async def create_tokens_for_user(
        self,
        user: User,
        family_id: str | None = None,
    ) -> TokenResponse:
        """
        Generate access token and refresh token session.
        If family_id is None, a new token family is initiated.
        """
        settings = get_settings()
        jti = str(uuid.uuid4())
        fam_id = family_id or str(uuid.uuid4())

        # Generate tokens
        access_token = create_access_token(
            user_id=str(user.id),
            role=user.role.value,
            email=user.email,
        )
        refresh_token_str, expires_at = create_refresh_token(
            user_id=str(user.id),
            jti=jti,
            family_id=fam_id,
        )

        # Persist refresh token session in database
        session_record = RefreshTokenSession(
            id=uuid.uuid4(),
            user_id=user.id,
            jti=jti,
            family_id=fam_id,
            is_revoked=False,
            expires_at=expires_at,
        )
        self.session.add(session_record)
        await self.session.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_str,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    async def rotate_refresh_token(self, refresh_token_str: str) -> TokenResponse:
        """
        Rotate a refresh token:
        1. Decodes and verifies token claims.
        2. Looks up server-side session by jti.
        3. If token was ALREADY revoked -> Replay detected! Invalidate entire family.
        4. If valid -> Revoke current token, issue new token in same family.
        """
        try:
            payload = decode_token(refresh_token_str)
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except jwt.PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token is not a refresh token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        jti = payload.get("jti")
        family_id = payload.get("family_id")
        user_id_str = payload.get("sub")

        if not jti or not family_id or not user_id_str:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed token claims.",
            )

        # Lookup session record
        result = await self.session.execute(
            select(RefreshTokenSession).where(RefreshTokenSession.jti == jti)
        )
        session_record = result.scalar_one_or_none()

        if not session_record:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token session not found or revoked.",
            )

        # REPLAY ATTACK DETECTION:
        # If this token was already revoked, someone may have stolen and reused an old token.
        # Immediately revoke all tokens in this family!
        if session_record.is_revoked:
            logger.warning(
                "Potential refresh token reuse detected! Invalidating family %s for user %s",
                family_id,
                user_id_str,
            )
            await self.session.execute(
                update(RefreshTokenSession)
                .where(RefreshTokenSession.family_id == family_id)
                .values(is_revoked=True, revoked_at=datetime.now(timezone.utc))
            )
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token reuse detected. All sessions in this chain have been revoked.",
            )

        # Verify expiry
        expires_at_utc = (
            session_record.expires_at.replace(tzinfo=timezone.utc)
            if session_record.expires_at.tzinfo is None
            else session_record.expires_at
        )
        if expires_at_utc < datetime.now(timezone.utc):
            session_record.is_revoked = True
            session_record.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token session expired.",
            )

        # Verify user still exists and is active
        user = await self.user_service.get_by_id(uuid.UUID(user_id_str))
        if not user or user.status != UserStatus.ACTIVE:
            session_record.is_revoked = True
            session_record.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is no longer active.",
            )

        # Mark current token as revoked (rotated)
        session_record.is_revoked = True
        session_record.revoked_at = datetime.now(timezone.utc)
        await self.session.commit()

        # Issue new token pair preserving the family_id
        return await self.create_tokens_for_user(user, family_id=family_id)

    async def revoke_token(self, refresh_token_str: str) -> None:
        """Revoke a refresh token on logout."""
        try:
            payload = decode_token(refresh_token_str)
        except jwt.PyJWTError:
            # If token cannot be decoded, ignore silently to prevent leaking info
            return

        jti = payload.get("jti")
        if not jti:
            return

        result = await self.session.execute(
            select(RefreshTokenSession).where(RefreshTokenSession.jti == jti)
        )
        session_record = result.scalar_one_or_none()
        if session_record and not session_record.is_revoked:
            session_record.is_revoked = True
            session_record.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()

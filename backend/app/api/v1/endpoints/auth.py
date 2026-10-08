"""
Authentication API endpoints.

Endpoints:
- POST /api/v1/auth/register : Register a new passenger account
- POST /api/v1/auth/login    : Authenticate credentials and receive tokens
- POST /api/v1/auth/refresh  : Rotate refresh token and receive new tokens
- POST /api/v1/auth/logout   : Revoke refresh token
- GET  /api/v1/auth/me       : Retrieve current authenticated user profile
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.core.database import get_db_session
from app.models.user import User
from app.schemas.token import LogoutRequest, TokenRefreshRequest, TokenResponse
from app.schemas.user import UserLoginRequest, UserRegisterRequest, UserResponse
from app.services.auth_service import AuthService
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new passenger account",
)
async def register(
    request: UserRegisterRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Public registration endpoint.
    Forces role to PASSENGER to prevent privilege escalation.
    Validates input schemas, normalizes email, and hashes password using Argon2id.
    """
    user_service = UserService(session)
    user = await user_service.create_user(request, enforce_passenger_role=True)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT token pair",
)
async def login(
    request: UserLoginRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Authenticate email and password.
    Returns short-lived access token and rotatable refresh token.
    """
    auth_service = AuthService(session)
    user = await auth_service.authenticate_user(request.email, request.password)
    return await auth_service.create_tokens_for_user(user)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token",
)
async def refresh_tokens(
    request: TokenRefreshRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Rotate refresh token. Detects replay attacks and revokes token family if reused.
    """
    auth_service = AuthService(session)
    return await auth_service.rotate_refresh_token(request.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="Log out and revoke refresh token",
)
async def logout(
    request: LogoutRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, str]:
    """
    Revoke the specified refresh token session.
    """
    auth_service = AuthService(session)
    await auth_service.revoke_token(request.refresh_token)
    return {"message": "Successfully logged out."}


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get authenticated user profile",
)
async def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> Any:
    """
    Retrieve profile details of the currently authenticated user.
    """
    return current_user

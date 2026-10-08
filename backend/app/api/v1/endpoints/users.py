"""
User management API endpoints.

Enforces Role-Based Access Control:
- General listing and administrative updates require ADMIN or SUPER_ADMIN.
- IDOR/BOLA protection: users can only fetch their own record unless they have admin roles.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import UserResponse, UserStatusUpdateRequest
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=list[UserResponse],
    summary="List users (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def list_users(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[User]:
    """List system users with pagination (restricted to administrators)."""
    user_service = UserService(session)
    return await user_service.list_users(offset=offset, limit=limit)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID",
)
async def get_user_by_id(
    user_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Retrieve user by UUID.
    Protected against IDOR/BOLA: non-admin users cannot access profiles of other users.
    """
    if current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN) and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this user's profile.",
        )

    user_service = UserService(session)
    user = await user_service.get_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return user


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
    summary="Update user status (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_user_status(
    user_id: uuid.UUID,
    request: UserStatusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update user account status (restricted to administrators)."""
    user_service = UserService(session)
    user = await user_service.get_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return await user_service.update_status(user, request.status)

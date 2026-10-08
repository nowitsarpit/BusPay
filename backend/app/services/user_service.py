"""
User service: encapsulates all user database interactions and business invariants.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.schemas.user import UserRegisterRequest


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.email == email.strip().lower())
        )
        return result.scalar_one_or_none()

    async def get_by_phone(self, phone: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.phone == phone)
        )
        return result.scalar_one_or_none()

    async def create_user(
        self,
        request: UserRegisterRequest,
        enforce_passenger_role: bool = True,
    ) -> User:
        """
        Create a new user ensuring unique email and phone constraints.
        If enforce_passenger_role is True (public registration), forces PASSENGER role
        to prevent privilege escalation.
        """
        # Check duplicate email
        existing_email = await self.get_by_email(request.email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email address already exists.",
            )

        # Check duplicate phone
        existing_phone = await self.get_by_phone(request.phone)
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this phone number already exists.",
            )

        assigned_role = UserRole.PASSENGER if enforce_passenger_role else request.role

        user = User(
            id=uuid.uuid4(),
            name=request.name.strip(),
            email=request.email,
            phone=request.phone,
            password_hash=hash_password(request.password),
            role=assigned_role,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )

        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def list_users(self, offset: int = 0, limit: int = 50) -> Sequence[User]:
        result = await self.session.execute(
            select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
        )
        return result.scalars().all()

    async def update_status(self, user: User, new_status: UserStatus) -> User:
        user.status = new_status
        await self.session.commit()
        await self.session.refresh(user)
        return user

"""
User request and response Pydantic schemas.

Design notes:
- Input data from the client is never trusted implicitly.
- Emails are validated and normalized to lowercase.
- Phones are normalized to clean strings.
- Passwords must meet minimum complexity criteria (>= 8 chars, mix of digits and letters).
- Response schemas strictly omit any credential or security token fields.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole, UserStatus


class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150, description="Full name")
    email: EmailStr = Field(..., description="Unique email address")
    phone: str = Field(..., min_length=7, max_length=20, description="Phone number")
    password: str = Field(..., min_length=8, max_length=128, description="Account password")
    role: UserRole = Field(default=UserRole.PASSENGER, description="User role")

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("phone", mode="after")
    @classmethod
    def normalize_phone(cls, v: str) -> str:
        cleaned = re.sub(r"[\s\-\(\)]", "", v.strip())
        if not re.match(r"^\+?[0-9]{7,15}$", cleaned):
            raise ValueError("Invalid phone number format. Must contain 7 to 15 digits.")
        return cleaned

    @field_validator("password", mode="after")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit.")
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(..., min_length=1, description="Account password")

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    phone: str
    role: UserRole
    status: UserStatus
    is_verified: bool
    created_at: datetime
    updated_at: datetime


class UserStatusUpdateRequest(BaseModel):
    status: UserStatus

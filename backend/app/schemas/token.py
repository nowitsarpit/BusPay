"""
Authentication token request and response schemas.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.user import UserResponse


class TokenResponse(BaseModel):
    access_token: str = Field(..., description="Short-lived JWT access token")
    refresh_token: str = Field(..., description="Rotatable refresh token")
    token_type: str = Field(default="bearer", description="Token scheme")
    expires_in: int = Field(..., description="Access token expiration in seconds")
    user: UserResponse = Field(..., description="Authenticated user summary")


class TokenRefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10, description="Valid refresh token")


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10, description="Refresh token to revoke")

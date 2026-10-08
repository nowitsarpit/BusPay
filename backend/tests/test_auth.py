"""
Automated tests for Sprint 2: Authentication & Users.

Verified Scenarios:
1. Successful registration
2. Duplicate email rejection (HTTP 409)
3. Duplicate phone rejection (HTTP 409)
4. Invalid registration data (password complexity, malformed phone, invalid email)
5. Successful login returning access and refresh tokens
6. Incorrect password rejection (HTTP 401)
7. Nonexistent user rejection (HTTP 401)
8. Disabled/suspended account rejection (HTTP 403)
9. Protected endpoint without authentication (HTTP 401)
10. Protected endpoint with invalid token (HTTP 401)
11. Expired access token rejection (HTTP 401)
12. Valid refresh token rotation returning new token pair
13. Refresh token rotation (old token cannot be reused normally)
14. Refresh token replay detection (reusing revoked token revokes entire token family)
15. Logout revocation (revoked token cannot refresh)
16. Role-based authorization (PASSENGER forbidden on admin endpoints)
17. Unauthorized profile access (IDOR / BOLA protection on /users/{id})
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import UserRole, UserStatus
from app.models.user import User


@pytest.fixture
def user_payload() -> dict[str, str]:
    return {
        "name": "Jane Passenger",
        "email": "jane.passenger@example.com",
        "phone": "+1234567890",
        "password": "SecurePassword123",
    }


class TestUserRegistration:
    """Tests for POST /api/v1/auth/register."""

    @pytest.mark.asyncio
    async def test_successful_registration(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        response = await client.post("/api/v1/auth/register", json=user_payload)
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == user_payload["email"].lower()
        assert data["name"] == user_payload["name"]
        assert data["role"] == "PASSENGER"
        assert data["status"] == "ACTIVE"
        assert "password" not in data
        assert "password_hash" not in data

    @pytest.mark.asyncio
    async def test_duplicate_email_rejected(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        # First registration
        res1 = await client.post("/api/v1/auth/register", json=user_payload)
        assert res1.status_code == 201

        # Second registration with same email but different phone
        dup_payload = user_payload.copy()
        dup_payload["phone"] = "+1987654321"
        res2 = await client.post("/api/v1/auth/register", json=dup_payload)
        assert res2.status_code == 409
        assert "email" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_duplicate_phone_rejected(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        res1 = await client.post("/api/v1/auth/register", json=user_payload)
        assert res1.status_code == 201

        dup_payload = user_payload.copy()
        dup_payload["email"] = "different@example.com"
        res2 = await client.post("/api/v1/auth/register", json=dup_payload)
        assert res2.status_code == 409
        assert "phone" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_invalid_registration_data(self, client: AsyncClient) -> None:
        # Too short password / missing digit
        res_pw = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Jane",
                "email": "jane@example.com",
                "phone": "+1234567890",
                "password": "short",
            },
        )
        assert res_pw.status_code == 422

        # Invalid email
        res_email = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Jane",
                "email": "not-an-email",
                "phone": "+1234567890",
                "password": "ValidPassword123",
            },
        )
        assert res_email.status_code == 422

        # Malformed phone
        res_phone = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Jane",
                "email": "jane@example.com",
                "phone": "abc",
                "password": "ValidPassword123",
            },
        )
        assert res_phone.status_code == 422


class TestUserLogin:
    """Tests for POST /api/v1/auth/login."""

    @pytest.mark.asyncio
    async def test_successful_login(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)

        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        assert login_res.status_code == 200
        data = login_res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0
        assert data["user"]["email"] == user_payload["email"].lower()

    @pytest.mark.asyncio
    async def test_incorrect_password(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)

        res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": "WrongPassword999",
            },
        )
        assert res.status_code == 401
        assert "invalid email or password" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_nonexistent_user(self, client: AsyncClient) -> None:
        res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "ghost@example.com",
                "password": "AnyPassword123",
            },
        )
        assert res.status_code == 401
        assert "invalid email or password" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_disabled_account(
        self, client: AsyncClient, user_payload: dict[str, str], test_engine
    ) -> None:
        reg_res = await client.post("/api/v1/auth/register", json=user_payload)
        user_id = uuid.UUID(reg_res.json()["id"])

        # Manually set user status to SUSPENDED
        async with AsyncSession(test_engine) as session:
            user = await session.get(User, user_id)
            user.status = UserStatus.SUSPENDED
            await session.commit()

        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        assert login_res.status_code == 403
        assert "suspended" in login_res.json()["detail"].lower()


class TestTokenProtection:
    """Tests for protected endpoints and token validation."""

    @pytest.mark.asyncio
    async def test_protected_endpoint_without_token(self, client: AsyncClient) -> None:
        res = await client.get("/api/v1/auth/me")
        assert res.status_code == 401

    @pytest.mark.asyncio
    async def test_protected_endpoint_with_invalid_token(self, client: AsyncClient) -> None:
        res = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert res.status_code == 401

    @pytest.mark.asyncio
    async def test_expired_access_token(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        reg_res = await client.post("/api/v1/auth/register", json=user_payload)
        user_id = reg_res.json()["id"]

        # Generate an already-expired access token (-1 minute)
        expired_token = create_access_token(
            user_id=user_id,
            role="PASSENGER",
            email=user_payload["email"],
            expires_delta=timedelta(minutes=-1),
        )

        res = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert res.status_code == 401
        assert "expired" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_authenticated_profile_retrieval(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        token = login_res.json()["access_token"]

        me_res = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["email"] == user_payload["email"].lower()


class TestRefreshTokenFlow:
    """Tests for refresh token rotation, revocation, and replay detection."""

    @pytest.mark.asyncio
    async def test_valid_refresh_rotation(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        tokens1 = login_res.json()
        refresh_token_1 = tokens1["refresh_token"]

        # Rotate refresh token
        ref_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token_1},
        )
        assert ref_res.status_code == 200
        tokens2 = ref_res.json()
        assert "access_token" in tokens2
        assert "refresh_token" in tokens2
        assert tokens2["refresh_token"] != refresh_token_1

    @pytest.mark.asyncio
    async def test_replay_attack_detection_revokes_family(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        refresh_1 = login_res.json()["refresh_token"]

        # Valid rotation to refresh_2
        rot_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_1},
        )
        assert rot_res.status_code == 200
        refresh_2 = rot_res.json()["refresh_token"]

        # Attack scenario: malicious actor tries to replay old refresh_1!
        replay_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_1},
        )
        assert replay_res.status_code == 401
        assert "reuse detected" in replay_res.json()["detail"].lower()

        # Since reuse was detected, the legitimate refresh_2 must now ALSO be invalid!
        blocked_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_2},
        )
        assert blocked_res.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_revocation(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        refresh_token = login_res.json()["refresh_token"]

        # Logout
        logout_res = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refresh_token},
        )
        assert logout_res.status_code == 200

        # Attempt to refresh with logged-out token
        ref_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert ref_res.status_code == 401


class TestAuthorizationAndBOLA:
    """Tests for role-based access control and IDOR/BOLA protection."""

    @pytest.mark.asyncio
    async def test_passenger_cannot_list_users(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        await client.post("/api/v1/auth/register", json=user_payload)
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        token = login_res.json()["access_token"]

        # Attempt admin-only endpoint /api/v1/users
        res = await client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403
        assert "operation not permitted" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_idor_protection_cannot_access_other_user(
        self, client: AsyncClient, user_payload: dict[str, str]
    ) -> None:
        # User 1
        await client.post("/api/v1/auth/register", json=user_payload)
        login1 = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user_payload["email"],
                "password": user_payload["password"],
            },
        )
        token1 = login1.json()["access_token"]

        # User 2
        p2 = user_payload.copy()
        p2["email"] = "other@example.com"
        p2["phone"] = "+1999888777"
        res2 = await client.post("/api/v1/auth/register", json=p2)
        user2_id = res2.json()["id"]

        # User 1 attempts to access User 2's profile by ID
        idor_res = await client.get(
            f"/api/v1/users/{user2_id}",
            headers={"Authorization": f"Bearer {token1}"},
        )
        assert idor_res.status_code == 403
        assert "permission" in idor_res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_admin_can_list_users(
        self, client: AsyncClient, test_engine
    ) -> None:
        admin_id = uuid.uuid4()
        # Seed an admin directly
        async with AsyncSession(test_engine) as session:
            admin = User(
                id=admin_id,
                name="Admin User",
                email="admin@buspay.local",
                phone="+1112223334",
                password_hash=hash_password("AdminPass123!"),
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
                is_verified=True,
            )
            session.add(admin)
            await session.commit()

        admin_token = create_access_token(
            user_id=str(admin_id),
            role="ADMIN",
            email="admin@buspay.local",
        )

        res = await client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert res.status_code == 200
        users_list = res.json()
        assert len(users_list) >= 1

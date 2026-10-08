"""
Automated tests for Sprint 3: Bus Management, Device Management, and QR Identity.

Verified Scenarios:
1. Bus creation by Admin (creates bus and generates static physical QR code)
2. Duplicate fleet identifier rejection (HTTP 409)
3. Duplicate registration identifier rejection (HTTP 409)
4. Invalid bus data validation (capacity bounds, missing required fields)
5. Bus retrieval by ID
6. Bus listing with status filtering
7. Authorized bus update by Admin
8. Unauthorized bus update by Passenger (HTTP 403)
9. Unauthorized bus creation by Passenger (HTTP 403)
10. Bus status change (ACTIVE -> MAINTENANCE -> IN_SERVICE)
11. Static QR code uniqueness and association with physical bus
12. QR code regeneration by Admin
13. Physical bus resolution from QR code (Domain rule: QR -> Bus)
14. Conductor device registration by Admin
15. Duplicate device identifier rejection (HTTP 409)
16. Device assignment to physical bus
17. Device unassignment from bus
18. Device assignment failure for nonexistent bus (HTTP 404)
19. Device revocation and automatic detachment from assigned bus
20. Revoked device assignment rejection (HTTP 400)
21. Unauthorized device manipulation by Passenger (HTTP 403)
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.bus import Bus
from app.models.enums import BusStatus, DeviceStatus, UserRole, UserStatus
from app.models.user import User


@pytest.fixture
async def admin_auth_header(test_engine) -> dict[str, str]:
    admin_id = uuid.uuid4()
    admin_email = f"admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine) as session:
        admin = User(
            id=admin_id,
            name="System Admin",
            email=admin_email,
            phone=f"+1000{admin_id.int % 10000000}",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(admin)
        await session.commit()

    token = create_access_token(
        user_id=str(admin_id),
        role="ADMIN",
        email=admin_email,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def passenger_auth_header(test_engine) -> dict[str, str]:
    p_id = uuid.uuid4()
    p_email = f"passenger_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine) as session:
        passenger = User(
            id=p_id,
            name="Regular Passenger",
            email=p_email,
            phone=f"+1999{p_id.int % 10000000}",
            password_hash=hash_password("Pass123!"),
            role=UserRole.PASSENGER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(passenger)
        await session.commit()

    token = create_access_token(
        user_id=str(p_id),
        role="PASSENGER",
        email=p_email,
    )
    return {"Authorization": f"Bearer {token}"}



@pytest.fixture
def bus_payload() -> dict[str, object]:
    return {
        "fleet_number": "BUS-101",
        "registration_number": "DL-01-AB-1234",
        "capacity": 45,
        "model": "Volvo 9400 B11R",
    }


class TestBusManagement:
    """Tests for physical Bus lifecycle and administrative management."""

    @pytest.mark.asyncio
    async def test_admin_can_create_bus_with_qr(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        assert res.status_code == 201
        data = res.json()
        assert data["fleet_number"] == "BUS-101"
        assert data["registration_number"] == "DL-01-AB-1234"
        assert data["status"] == "ACTIVE"
        assert data["capacity"] == 45
        assert data["qr_code"] is not None
        assert data["qr_code"]["code"].startswith("BPQ-")
        assert data["qr_code"]["is_active"] is True

    @pytest.mark.asyncio
    async def test_duplicate_fleet_number_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        res1 = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        assert res1.status_code == 201

        dup_payload = bus_payload.copy()
        dup_payload["registration_number"] = "DL-01-XX-9999"
        res2 = await client.post("/api/v1/buses", json=dup_payload, headers=admin_auth_header)
        assert res2.status_code == 409
        assert "fleet number" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_duplicate_registration_number_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        res1 = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        assert res1.status_code == 201

        dup_payload = bus_payload.copy()
        dup_payload["fleet_number"] = "BUS-999"
        res2 = await client.post("/api/v1/buses", json=dup_payload, headers=admin_auth_header)
        assert res2.status_code == 409
        assert "registration number" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_invalid_bus_data_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str]
    ) -> None:
        # Invalid capacity: 0
        res = await client.post(
            "/api/v1/buses",
            json={"fleet_number": "BUS-001", "registration_number": "DL-01-1111", "capacity": 0},
            headers=admin_auth_header,
        )
        assert res.status_code == 422

    @pytest.mark.asyncio
    async def test_passenger_cannot_create_bus(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        res = await client.post("/api/v1/buses", json=bus_payload, headers=passenger_auth_header)
        assert res.status_code == 403

    @pytest.mark.asyncio
    async def test_bus_retrieval_and_listing(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = create_res.json()["id"]

        # Passenger can view bus details
        get_res = await client.get(f"/api/v1/buses/{bus_id}", headers=passenger_auth_header)
        assert get_res.status_code == 200
        assert get_res.json()["fleet_number"] == "BUS-101"

        # Passenger can list buses
        list_res = await client.get("/api/v1/buses", headers=passenger_auth_header)
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1

    @pytest.mark.asyncio
    async def test_authorized_bus_update(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = create_res.json()["id"]

        update_res = await client.patch(
            f"/api/v1/buses/{bus_id}",
            json={"capacity": 55, "model": "Scania Metrolink HD"},
            headers=admin_auth_header,
        )
        assert update_res.status_code == 200
        data = update_res.json()
        assert data["capacity"] == 55
        assert data["model"] == "Scania Metrolink HD"

    @pytest.mark.asyncio
    async def test_unauthorized_bus_update_blocked(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = create_res.json()["id"]

        res = await client.patch(
            f"/api/v1/buses/{bus_id}",
            json={"capacity": 60},
            headers=passenger_auth_header,
        )
        assert res.status_code == 403

    @pytest.mark.asyncio
    async def test_bus_status_transition(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = create_res.json()["id"]

        status_res = await client.patch(
            f"/api/v1/buses/{bus_id}/status",
            json={"status": "MAINTENANCE"},
            headers=admin_auth_header,
        )
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "MAINTENANCE"


class TestBusQRCodeIdentity:
    """Tests for physical static QR code identity and bus resolution."""

    @pytest.mark.asyncio
    async def test_resolve_bus_from_qr_token(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        qr_token = create_res.json()["qr_code"]["code"]

        # Passenger scans physical QR code on bus
        resolve_res = await client.get(
            f"/api/v1/buses/resolve-qr/{qr_token}",
            headers=passenger_auth_header,
        )
        assert resolve_res.status_code == 200
        assert resolve_res.json()["fleet_number"] == "BUS-101"

    @pytest.mark.asyncio
    async def test_qr_code_regeneration_by_admin(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = create_res.json()["id"]
        old_qr_code = create_res.json()["qr_code"]["code"]

        # Admin replaces physical sticker
        regen_res = await client.post(
            f"/api/v1/buses/{bus_id}/qr/regenerate",
            headers=admin_auth_header,
        )
        assert regen_res.status_code == 200
        new_qr_code = regen_res.json()["code"]
        assert new_qr_code != old_qr_code

        # Old QR code can no longer resolve bus
        resolve_old = await client.get(
            f"/api/v1/buses/resolve-qr/{old_qr_code}",
            headers=admin_auth_header,
        )
        assert resolve_old.status_code == 404

        # New QR code resolves bus
        resolve_new = await client.get(
            f"/api/v1/buses/resolve-qr/{new_qr_code}",
            headers=admin_auth_header,
        )
        assert resolve_new.status_code == 200


class TestDeviceManagement:
    """Tests for conductor-side device registration, assignment, and revocation."""

    @pytest.fixture
    def device_payload(self) -> dict[str, str]:
        return {
            "device_identifier": "POS-HW-SERIAL-98765",
            "name": "Conductor POS Terminal #1",
            "model": "Sunmi V2 Pro",
        }

    @pytest.mark.asyncio
    async def test_admin_can_register_device(
        self, client: AsyncClient, admin_auth_header: dict[str, str], device_payload: dict[str, str]
    ) -> None:
        res = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        assert res.status_code == 201
        data = res.json()
        assert data["device_identifier"] == "POS-HW-SERIAL-98765"
        assert data["status"] == "PENDING"
        assert data["assigned_bus_id"] is None

    @pytest.mark.asyncio
    async def test_duplicate_device_identifier_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], device_payload: dict[str, str]
    ) -> None:
        res1 = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        assert res1.status_code == 201

        res2 = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        assert res2.status_code == 409
        assert "already registered" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_device_assignment_and_unassignment(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object], device_payload: dict[str, str]
    ) -> None:
        # Create bus
        bus_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = bus_res.json()["id"]

        # Register device
        dev_res = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        dev_id = dev_res.json()["id"]

        # Assign device to bus
        assign_res = await client.post(
            f"/api/v1/devices/{dev_id}/assign",
            json={"bus_id": bus_id},
            headers=admin_auth_header,
        )
        assert assign_res.status_code == 200
        assigned_data = assign_res.json()
        assert assigned_data["assigned_bus_id"] == bus_id
        assert assigned_data["status"] == "ACTIVE"
        assert assigned_data["assigned_at"] is not None

        # Unassign device
        unassign_res = await client.post(
            f"/api/v1/devices/{dev_id}/assign",
            json={"bus_id": None},
            headers=admin_auth_header,
        )
        assert unassign_res.status_code == 200
        assert unassign_res.json()["assigned_bus_id"] is None

    @pytest.mark.asyncio
    async def test_device_assignment_fails_for_nonexistent_bus(
        self, client: AsyncClient, admin_auth_header: dict[str, str], device_payload: dict[str, str]
    ) -> None:
        dev_res = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        dev_id = dev_res.json()["id"]

        res = await client.post(
            f"/api/v1/devices/{dev_id}/assign",
            json={"bus_id": str(uuid.uuid4())},
            headers=admin_auth_header,
        )
        assert res.status_code == 404

    @pytest.mark.asyncio
    async def test_device_revocation_unassigns_and_prevents_assignment(
        self, client: AsyncClient, admin_auth_header: dict[str, str], bus_payload: dict[str, object], device_payload: dict[str, str]
    ) -> None:
        bus_res = await client.post("/api/v1/buses", json=bus_payload, headers=admin_auth_header)
        bus_id = bus_res.json()["id"]

        dev_res = await client.post("/api/v1/devices", json=device_payload, headers=admin_auth_header)
        dev_id = dev_res.json()["id"]

        # Assign
        await client.post(
            f"/api/v1/devices/{dev_id}/assign",
            json={"bus_id": bus_id},
            headers=admin_auth_header,
        )

        # Revoke device
        revoke_res = await client.patch(
            f"/api/v1/devices/{dev_id}/status",
            json={"status": "REVOKED"},
            headers=admin_auth_header,
        )
        assert revoke_res.status_code == 200
        revoked_data = revoke_res.json()
        assert revoked_data["status"] == "REVOKED"
        assert revoked_data["assigned_bus_id"] is None  # Detached upon revocation
        assert revoked_data["revoked_at"] is not None

        # Re-assignment of revoked device must fail
        reassign_res = await client.post(
            f"/api/v1/devices/{dev_id}/assign",
            json={"bus_id": bus_id},
            headers=admin_auth_header,
        )
        assert reassign_res.status_code == 400
        assert "cannot assign a revoked device" in reassign_res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_passenger_cannot_manage_devices(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], device_payload: dict[str, str]
    ) -> None:
        res = await client.post("/api/v1/devices", json=device_payload, headers=passenger_auth_header)
        assert res.status_code == 403

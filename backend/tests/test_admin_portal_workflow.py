from __future__ import annotations

import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import UserRole, UserStatus
from app.models.user import User


@pytest.fixture
async def admin_headers(test_engine) -> dict[str, str]:
    uid = uuid.uuid4()
    email = f"admin_{uid.hex[:6]}@buspay.com"
    async with AsyncSession(test_engine) as session:
        user = User(
            id=uid,
            name="Admin User",
            email=email,
            phone=f"+91{str(uid.int)[:10]}",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(user)
        await session.commit()
    token = create_access_token(user_id=str(uid), email=email, role=UserRole.ADMIN)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def passenger_headers(test_engine) -> dict[str, str]:
    uid = uuid.uuid4()
    email = f"pass_{uid.hex[:6]}@buspay.com"
    async with AsyncSession(test_engine) as session:
        user = User(
            id=uid,
            name="Passenger User",
            email=email,
            phone=f"+91{str(uid.int)[:10]}",
            password_hash=hash_password("PassPass123!"),
            role=UserRole.PASSENGER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(user)
        await session.commit()
    token = create_access_token(user_id=str(uid), email=email, role=UserRole.PASSENGER)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_admin_portal_full_workflow(
    client: AsyncClient,
    admin_headers: dict[str, str],
    passenger_headers: dict[str, str],
):
    """
    Comprehensive integration test for Sprint 13 Admin Portal capabilities:
    - RBAC enforcement (regular passenger cannot access admin resources)
    - Bus fleet registration and QR retrieval
    - POS/Device management and bus binding
    - Waypoint stops and route corridor sequencing
    - Tariff configuration and activation
    - Dispatching, activating, and completing trips
    - Audit ledger verification: tickets, payments, and telemetry metrics
    """
    # 1. RBAC Test: Non-admin passenger should be forbidden from creating buses
    non_admin_res = await client.post(
        "/api/v1/buses",
        json={
            "fleet_number": "BUS-FORBIDDEN-01",
            "registration_number": "KA-01-XX-0001",
            "capacity": 40,
        },
        headers=passenger_headers,
    )
    assert non_admin_res.status_code == 403

    # 2. Admin Bus Creation & QR Retrieval
    bus_res = await client.post(
        "/api/v1/buses",
        json={
            "fleet_number": "BUS-ADM-101",
            "registration_number": "KA-01-AD-1010",
            "capacity": 45,
            "model": "Tata Starbus Ultra",
        },
        headers=admin_headers,
    )
    assert bus_res.status_code == 201
    bus_data = bus_res.json()
    bus_id = bus_data["id"]

    # Verify bus QR is retrievable
    qr_res = await client.get(
        f"/api/v1/buses/{bus_id}/qr",
        headers=admin_headers,
    )
    assert qr_res.status_code == 200
    qr_data = qr_res.json()
    assert qr_data["bus_id"] == bus_id
    assert "BPQ-" in qr_data["code"]

    # 3. Device Registration & Assignment
    device_res = await client.post(
        "/api/v1/devices",
        json={
            "device_identifier": "POS-ADM-DEVICE-999",
            "name": "Handheld POS Terminal #999",
        },
        headers=admin_headers,
    )
    assert device_res.status_code == 201
    device_id = device_res.json()["id"]

    # Assign device to bus
    assign_res = await client.post(
        f"/api/v1/devices/{device_id}/assign",
        json={"bus_id": bus_id},
        headers=admin_headers,
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assigned_bus_id"] == bus_id

    # 4. Stops Creation & Corridor Sequencing
    stop1_res = await client.post(
        "/api/v1/stops",
        json={
            "stop_code": "ADM-STP-1",
            "name": "Central Railway Station",
            "latitude": 12.9780,
            "longitude": 77.5720,
        },
        headers=admin_headers,
    )
    assert stop1_res.status_code == 201
    stop1_id = stop1_res.json()["id"]

    stop2_res = await client.post(
        "/api/v1/stops",
        json={
            "stop_code": "ADM-STP-2",
            "name": "Tech City Gate 1",
            "latitude": 12.9850,
            "longitude": 77.6050,
        },
        headers=admin_headers,
    )
    assert stop2_res.status_code == 201
    stop2_id = stop2_res.json()["id"]

    # Create Route Corridor
    route_res = await client.post(
        "/api/v1/routes",
        json={
            "route_number": "ADM-R-500",
            "name": "Central Station to Tech City Express",
            "description": "High frequency commuter corridor",
        },
        headers=admin_headers,
    )
    assert route_res.status_code == 201
    route_id = route_res.json()["id"]

    # Sequence Stop 1
    add_s1 = await client.post(
        f"/api/v1/routes/{route_id}/stops",
        json={
            "stop_id": stop1_id,
            "sequence": 1,
            "distance_from_origin_km": 0.0,
        },
        headers=admin_headers,
    )
    assert add_s1.status_code == 201

    # Sequence Stop 2
    add_s2 = await client.post(
        f"/api/v1/routes/{route_id}/stops",
        json={
            "stop_id": stop2_id,
            "sequence": 2,
            "distance_from_origin_km": 8.5,
        },
        headers=admin_headers,
    )
    assert add_s2.status_code == 201

    # 5. Fare Policy Configuration & Activation
    fare_res = await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Admin Test Tariff 2026",
            "route_id": route_id,
            "base_fare": "12.00",
            "base_distance_km": "2.00",
            "per_km_rate": "3.00",
            "minimum_fare": "12.00",
            "maximum_fare": "60.00",
            "currency": "INR",
            "is_active": False,
        },
        headers=admin_headers,
    )
    assert fare_res.status_code == 201
    fare_id = fare_res.json()["id"]

    # Activate Fare Policy
    act_fare_res = await client.patch(
        f"/api/v1/fares/configurations/{fare_id}/activate",
        headers=admin_headers,
    )
    assert act_fare_res.status_code == 200
    assert act_fare_res.json()["is_active"] is True

    # 6. Trip Dispatch & Lifecycle
    trip_res = await client.post(
        "/api/v1/trips",
        json={
            "bus_id": bus_id,
            "route_id": route_id,
            "device_id": device_id,
        },
        headers=admin_headers,
    )
    assert trip_res.status_code == 201
    trip_id = trip_res.json()["id"]
    assert trip_res.json()["status"] == "SCHEDULED"

    # Activate trip
    act_trip_res = await client.post(
        f"/api/v1/trips/{trip_id}/activate",
        headers=admin_headers,
    )
    assert act_trip_res.status_code == 200
    assert act_trip_res.json()["status"] == "ACTIVE"

    # 7. Audit Ledgers Verification
    # List Tickets
    tickets_res = await client.get(
        "/api/v1/tickets",
        headers=admin_headers,
    )
    assert tickets_res.status_code == 200
    assert isinstance(tickets_res.json(), list)

    # List Payments
    payments_res = await client.get(
        "/api/v1/payments",
        headers=admin_headers,
    )
    assert payments_res.status_code == 200
    assert isinstance(payments_res.json(), list)

    # Sync Latency Metrics
    metrics_res = await client.get(
        "/api/v1/sync/metrics/latency",
        headers=admin_headers,
    )
    assert metrics_res.status_code == 200
    assert isinstance(metrics_res.json(), list)

    # 8. Complete Trip
    comp_trip_res = await client.post(
        f"/api/v1/trips/{trip_id}/complete",
        headers=admin_headers,
    )
    assert comp_trip_res.status_code == 200
    assert comp_trip_res.json()["status"] == "COMPLETED"

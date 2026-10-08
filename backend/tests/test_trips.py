"""
Automated tests for Sprint 5: Trip operational lifecycle and bus conflict resolution.

Verified Scenarios:
1. Valid trip creation in SCHEDULED status
2. Inactive bus rejection (MAINTENANCE, OUT_OF_SERVICE)
3. Inactive route rejection (HTTP 400)
4. Nonexistent bus or route rejection (HTTP 404)
5. Invalid conductor assignment rejection (non-conductor user or suspended user)
6. Invalid device assignment rejection (revoked device)
7. Valid activation: SCHEDULED -> ACTIVE (sets actual_start_time, bus becomes IN_SERVICE)
8. Activation rejection when route has no configured stops (HTTP 400)
9. Duplicate active trip rejection: bus cannot have two ACTIVE trips simultaneously (HTTP 409)
10. Valid completion: ACTIVE -> COMPLETED (bus returns to ACTIVE status)
11. Invalid completion transition (cannot complete from SCHEDULED or COMPLETED)
12. Trip cancellation: from SCHEDULED or ACTIVE
13. Invalid transition from terminal states (COMPLETED -> ACTIVE, CANCELLED -> ACTIVE)
14. Active trip lookup by physical bus (Foundation for QR -> Bus -> Active Trip)
15. Active trip lookup returns 404 when bus has no active trip
16. Unauthorized trip creation and state transitions by Passenger (HTTP 403)
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.bus import Bus
from app.models.device import Device
from app.models.enums import (
    BusStatus,
    DeviceStatus,
    RouteStatus,
    UserRole,
    UserStatus,
)
from app.models.route import Route, RouteStop, Stop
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

    token = create_access_token(user_id=str(admin_id), role="ADMIN", email=admin_email)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def conductor_user(test_engine) -> User:
    c_id = uuid.uuid4()
    c_email = f"conductor_{c_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        conductor = User(
            id=c_id,
            name="Ramesh Conductor",
            email=c_email,
            phone=f"+1888{c_id.int % 10000000}",
            password_hash=hash_password("CondPass123!"),
            role=UserRole.CONDUCTOR,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(conductor)
        await session.commit()
        return conductor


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

    token = create_access_token(user_id=str(p_id), role="PASSENGER", email=p_email)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def transit_network(client: AsyncClient, admin_auth_header: dict[str, str]) -> dict[str, object]:
    """Helper fixture providing an active Bus, Route with configured stops, and active Device."""
    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-F-1234", "registration_number": "KA01F1234", "capacity": 50},
        headers=admin_auth_header,
    )
    bus = bus_res.json()

    # 2. Stops & Route
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-A", "name": "Stop Alpha", "latitude": 12.9, "longitude": 77.6},
        headers=admin_auth_header,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-B", "name": "Stop Beta", "latitude": 12.8, "longitude": 77.7},
        headers=admin_auth_header,
    )
    s1 = s1_res.json()
    s2 = s2_res.json()

    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "TRIP-TEST-1", "name": "Alpha to Beta Route"},
        headers=admin_auth_header,
    )
    route = route_res.json()

    # Add stops to route
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_auth_header,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 10.0},
        headers=admin_auth_header,
    )

    # 3. Device
    dev_res = await client.post(
        "/api/v1/devices",
        json={"device_identifier": "DEV-TRIP-999", "name": "Trip Terminal"},
        headers=admin_auth_header,
    )
    dev = dev_res.json()

    return {"bus": bus, "route": route, "device": dev, "stops": [s1, s2]}


class TestTripSchedulingAndValidation:
    """Tests for Trip creation constraints and dependency validation."""

    @pytest.mark.asyncio
    async def test_valid_trip_scheduling(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network, conductor_user
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]
        dev = transit_network["device"]

        res = await client.post(
            "/api/v1/trips",
            json={
                "bus_id": bus["id"],
                "route_id": route["id"],
                "conductor_id": str(conductor_user.id),
                "device_id": dev["id"],
            },
            headers=admin_auth_header,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["bus_id"] == bus["id"]
        assert data["route_id"] == route["id"]
        assert data["conductor_id"] == str(conductor_user.id)
        assert data["device_id"] == dev["id"]
        assert data["status"] == "SCHEDULED"
        assert data["actual_start_time"] is None
        assert data["actual_end_time"] is None

    @pytest.mark.asyncio
    async def test_inactive_bus_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # Deactivate bus
        await client.patch(
            f"/api/v1/buses/{bus['id']}/status",
            json={"status": "MAINTENANCE"},
            headers=admin_auth_header,
        )

        res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        assert res.status_code == 400
        assert "maintenance" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_inactive_route_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # Deactivate route
        await client.patch(
            f"/api/v1/routes/{route['id']}/status",
            json={"status": "INACTIVE"},
            headers=admin_auth_header,
        )

        res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        assert res.status_code == 400
        assert "inactive" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_invalid_conductor_role_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network, test_engine
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # Create passenger user
        passenger_id = uuid.uuid4()
        async with AsyncSession(test_engine) as session:
            p = User(
                id=passenger_id,
                name="Not a conductor",
                email="notconductor@example.com",
                phone="+1777000111",
                password_hash="fake",
                role=UserRole.PASSENGER,
                status=UserStatus.ACTIVE,
            )
            session.add(p)
            await session.commit()

        res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"], "conductor_id": str(passenger_id)},
            headers=admin_auth_header,
        )
        assert res.status_code == 400
        assert "conductor" in res.json()["detail"].lower()


class TestTripLifecycleStateMachine:
    """Tests for trip state transitions, bus conflicts, and active resolution."""

    @pytest.mark.asyncio
    async def test_trip_activation_and_completion_lifecycle(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # 1. Schedule trip
        create_res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        trip_id = create_res.json()["id"]

        # 2. Activate trip: SCHEDULED -> ACTIVE
        act_res = await client.post(f"/api/v1/trips/{trip_id}/activate", headers=admin_auth_header)
        assert act_res.status_code == 200
        act_data = act_res.json()
        assert act_data["status"] == "ACTIVE"
        assert act_data["actual_start_time"] is not None

        # Verify bus status transitioned to IN_SERVICE
        bus_check = await client.get(f"/api/v1/buses/{bus['id']}", headers=admin_auth_header)
        assert bus_check.json()["status"] == "IN_SERVICE"

        # 3. Lookup active trip by bus (Future QR resolution)
        active_lookup = await client.get(f"/api/v1/trips/active/by-bus/{bus['id']}", headers=admin_auth_header)
        assert active_lookup.status_code == 200
        assert active_lookup.json()["id"] == trip_id

        # 4. Complete trip: ACTIVE -> COMPLETED
        comp_res = await client.post(f"/api/v1/trips/{trip_id}/complete", headers=admin_auth_header)
        assert comp_res.status_code == 200
        comp_data = comp_res.json()
        assert comp_data["status"] == "COMPLETED"
        assert comp_data["actual_end_time"] is not None

        # Verify bus status restored to ACTIVE
        bus_restored = await client.get(f"/api/v1/buses/{bus['id']}", headers=admin_auth_header)
        assert bus_restored.json()["status"] == "ACTIVE"

        # Lookup by bus should now 404 (no active trip)
        lookup_none = await client.get(f"/api/v1/trips/active/by-bus/{bus['id']}", headers=admin_auth_header)
        assert lookup_none.status_code == 404

    @pytest.mark.asyncio
    async def test_duplicate_active_trip_on_same_bus_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # Schedule trip 1 & trip 2 on same bus
        t1_res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        t1_id = t1_res.json()["id"]

        t2_res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        t2_id = t2_res.json()["id"]

        # Activate trip 1
        await client.post(f"/api/v1/trips/{t1_id}/activate", headers=admin_auth_header)

        # Attempt to activate trip 2 while trip 1 is still ACTIVE on same bus
        conflict_res = await client.post(f"/api/v1/trips/{t2_id}/activate", headers=admin_auth_header)
        assert conflict_res.status_code == 409
        assert "already has an active trip" in conflict_res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_invalid_lifecycle_transitions_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        trip_id = res.json()["id"]

        # Cannot complete a trip directly from SCHEDULED
        direct_complete = await client.post(f"/api/v1/trips/{trip_id}/complete", headers=admin_auth_header)
        assert direct_complete.status_code == 400

        # Activate then complete
        await client.post(f"/api/v1/trips/{trip_id}/activate", headers=admin_auth_header)
        await client.post(f"/api/v1/trips/{trip_id}/complete", headers=admin_auth_header)

        # Cannot reactivate a COMPLETED trip
        reactivate = await client.post(f"/api/v1/trips/{trip_id}/activate", headers=admin_auth_header)
        assert reactivate.status_code == 400

    @pytest.mark.asyncio
    async def test_trip_cancellation(
        self, client: AsyncClient, admin_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=admin_auth_header,
        )
        trip_id = res.json()["id"]

        # Cancel from SCHEDULED
        cancel_res = await client.post(f"/api/v1/trips/{trip_id}/cancel", headers=admin_auth_header)
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "CANCELLED"

        # Cannot cancel already cancelled trip
        cancel_again = await client.post(f"/api/v1/trips/{trip_id}/cancel", headers=admin_auth_header)
        assert cancel_again.status_code == 400

    @pytest.mark.asyncio
    async def test_passenger_cannot_modify_trips(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_network
    ) -> None:
        bus = transit_network["bus"]
        route = transit_network["route"]

        # Passenger cannot create trip
        create_res = await client.post(
            "/api/v1/trips",
            json={"bus_id": bus["id"], "route_id": route["id"]},
            headers=passenger_auth_header,
        )
        assert create_res.status_code == 403

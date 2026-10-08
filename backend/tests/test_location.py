"""
Automated tests for Sprint 10: GPS & Location Intelligence.

Comprehensive verification of:
1. Real-Time Telemetry Ingestion:
   - Valid GPS ping ingestion from authorized operational devices
   - Automatic association with bus and active operational trip
   - Dual-layer storage (immutable history in BusLocationUpdate, upsert in BusLatestLocation)
   - Multiple updates correctly update latest projection while recording full history
   - Rejection of invalid coordinates (lat > 90, lon > 180)
   - Rejection of future timestamps (> 5m) and stale timestamps (> 24h)
   - Rejection of unassigned devices, unregistered devices, and revoked devices
2. Bus Latest Position Retrieval:
   - Successful retrieval of most recent GPS coordinate for a bus
   - 404 for buses without telemetry
   - 404 for nonexistent buses
   - 401 for unauthenticated requests
3. Geodesic Route Corridor Positioning & Intelligence:
   - High confidence stop detection near origin stop (Stop 1 -> next is Stop 2)
   - High confidence stop detection near intermediate stop (Stop 2 -> next is Stop 3)
   - Terminal stop detection (Stop 3 -> next is None)
   - Medium confidence classification in mid-corridor
   - Off-route classification when bus deviates beyond corridor threshold
   - 404 handling when trip or bus telemetry is absent
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import DeviceStatus, UserRole, UserStatus
from app.models.location import BusLatestLocation, BusLocationUpdate
from app.models.user import User


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
async def admin_token(test_engine) -> str:
    admin_id = uuid.uuid4()
    admin_email = f"loc_admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Location Admin",
            email=admin_email,
            phone=f"+1000{admin_id.int % 10000000}",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(admin)
        await session.commit()
    return create_access_token(user_id=str(admin_id), role="ADMIN", email=admin_email)


@pytest.fixture
async def conductor_user_and_token(test_engine) -> tuple[User, str]:
    c_id = uuid.uuid4()
    c_email = f"loc_conductor_{c_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        conductor = User(
            id=c_id,
            name="Location Conductor",
            email=c_email,
            phone=f"+1888{c_id.int % 10000000}",
            password_hash=hash_password("CondPass123!"),
            role=UserRole.CONDUCTOR,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(conductor)
        await session.commit()
    token = create_access_token(user_id=str(c_id), role="CONDUCTOR", email=c_email)
    return conductor, token


@pytest.fixture
async def passenger_user_and_token(test_engine) -> tuple[User, str]:
    p_id = uuid.uuid4()
    p_email = f"loc_passenger_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Location Passenger",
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
    return passenger, token


@pytest.fixture
async def transit_corridor(client: AsyncClient, admin_token: str, conductor_user_and_token) -> dict[str, object]:
    """Establishes an active bus, assigned device, 3-stop route corridor, and active trip."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    conductor, _ = conductor_user_and_token

    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-LOC-99", "registration_number": "KA01LOC99", "capacity": 55},
        headers=admin_headers,
    )
    bus = bus_res.json()

    # 2. Conductor POS Device assigned to Bus
    dev_res = await client.post(
        "/api/v1/devices",
        json={"device_identifier": "DEV-GPS-01", "name": "Conductor GPS Unit 1"},
        headers=admin_headers,
    )
    device = dev_res.json()

    # Assign device
    await client.post(
        f"/api/v1/devices/{device['id']}/assign",
        json={"bus_id": bus["id"]},
        headers=admin_headers,
    )

    # 3. 3-Stop Route Corridor: Majestic -> Corporation -> Lalbagh
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "LOC-MAJ", "name": "Majestic Bus Station", "latitude": 12.9767, "longitude": 77.5713},
        headers=admin_headers,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "LOC-CORP", "name": "Corporation Circle", "latitude": 12.9667, "longitude": 77.5870},
        headers=admin_headers,
    )
    s3_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "LOC-LAL", "name": "Lalbagh Main Gate", "latitude": 12.9507, "longitude": 77.5848},
        headers=admin_headers,
    )
    s1, s2, s3 = s1_res.json(), s2_res.json(), s3_res.json()

    # Route
    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "335-LOC", "name": "Majestic to Lalbagh Corridor"},
        headers=admin_headers,
    )
    route = route_res.json()

    # Add stops with sequence & canonical distance
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 2.2},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s3["id"], "sequence": 3, "distance_from_origin_km": 4.5},
        headers=admin_headers,
    )

    # 4. Schedule & Activate Trip
    scheduled_start = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    scheduled_end = (datetime.now(timezone.utc) + timedelta(minutes=50)).isoformat()
    trip_res = await client.post(
        "/api/v1/trips",
        json={
            "bus_id": bus["id"],
            "route_id": route["id"],
            "conductor_id": str(conductor.id),
            "device_id": device["id"],
            "scheduled_start": scheduled_start,
            "scheduled_end": scheduled_end,
        },
        headers=admin_headers,
    )
    trip = trip_res.json()

    # Activate trip
    act_res = await client.post(
        f"/api/v1/trips/{trip['id']}/activate",
        headers=admin_headers,
    )
    assert act_res.status_code == 200
    trip = act_res.json()

    return {
        "bus": bus,
        "device": device,
        "route": route,
        "stops": [s1, s2, s3],
        "trip": trip,
    }


# ---------------------------------------------------------------------------
# Test Suite 1: Telemetry Ingestion
# ---------------------------------------------------------------------------

class TestLocationIngestion:
    @pytest.mark.asyncio
    async def test_valid_location_ingestion(self, client: AsyncClient, transit_corridor, test_engine):
        bus = transit_corridor["bus"]
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]

        payload = {
            "latitude": 12.9767,
            "longitude": 77.5713,
            "speed_kmh": 24.5,
            "heading_degrees": 135.0,
            "accuracy_meters": 4.2,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        res = await client.post(
            "/api/v1/location/ingest",
            json=payload,
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["bus_id"] == bus["id"]
        assert data["device_id"] == device["id"]
        assert data["trip_id"] == trip["id"]
        assert data["latitude"] == pytest.approx(12.9767)
        assert data["longitude"] == pytest.approx(77.5713)
        assert data["speed_kmh"] == 24.5

        # Verify DB records
        async with AsyncSession(test_engine, expire_on_commit=False) as session:
            updates = (
                await session.execute(
                    select(BusLocationUpdate).where(BusLocationUpdate.bus_id == uuid.UUID(bus["id"]))
                )
            ).scalars().all()
            assert len(updates) == 1
            assert updates[0].speed_kmh == 24.5

            latest = await session.get(BusLatestLocation, uuid.UUID(bus["id"]))
            assert latest is not None
            assert latest.latitude == pytest.approx(12.9767)

    @pytest.mark.asyncio
    async def test_multiple_ingestions_update_latest_and_accumulate_history(
        self, client: AsyncClient, transit_corridor, test_engine
    ):
        bus = transit_corridor["bus"]
        device = transit_corridor["device"]

        # Ping 1
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "speed_kmh": 20.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        # Ping 2 (moved further along)
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9720,
                "longitude": 77.5750,
                "speed_kmh": 35.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        async with AsyncSession(test_engine, expire_on_commit=False) as session:
            updates = (
                await session.execute(
                    select(BusLocationUpdate).where(BusLocationUpdate.bus_id == uuid.UUID(bus["id"]))
                )
            ).scalars().all()
            assert len(updates) == 2

            latest = await session.get(BusLatestLocation, uuid.UUID(bus["id"]))
            assert latest is not None
            assert latest.latitude == pytest.approx(12.9720)
            assert latest.speed_kmh == 35.0

    @pytest.mark.asyncio
    async def test_invalid_coordinates_rejected(self, client: AsyncClient, transit_corridor):
        device = transit_corridor["device"]

        # Latitude > 90
        res1 = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 95.0,
                "longitude": 77.5713,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res1.status_code == 422

        # Longitude < -180
        res2 = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.0,
                "longitude": -185.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res2.status_code == 422

    @pytest.mark.asyncio
    async def test_future_and_stale_timestamps_rejected(self, client: AsyncClient, transit_corridor):
        device = transit_corridor["device"]

        # Future timestamp (> 5 mins)
        future_ts = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        res_future = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "timestamp": future_ts,
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res_future.status_code == 422
        assert "future" in res_future.json()["detail"].lower()

        # Stale timestamp (> 24 hours)
        stale_ts = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        res_stale = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "timestamp": stale_ts,
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res_stale.status_code == 422
        assert "stale" in res_stale.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_unregistered_device_rejected(self, client: AsyncClient):
        res = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": "DEV-NONEXISTENT-999"},
        )
        assert res.status_code == 404

    @pytest.mark.asyncio
    async def test_unassigned_device_rejected(self, client: AsyncClient, admin_token: str):
        # Create unassigned device and activate its status
        dev_res = await client.post(
            "/api/v1/devices",
            json={"device_identifier": "DEV-UNASSIGNED-88", "name": "Unassigned POS"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        dev = dev_res.json()

        await client.patch(
            f"/api/v1/devices/{dev['id']}/status",
            json={"status": "ACTIVE"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        res = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": dev["device_identifier"]},
        )
        assert res.status_code == 400
        assert "not assigned" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_revoked_device_rejected(
        self, client: AsyncClient, admin_token: str, transit_corridor, test_engine
    ):
        device = transit_corridor["device"]

        # Revoke device status in DB
        async with AsyncSession(test_engine, expire_on_commit=False) as session:
            dev_obj = await session.get(User, uuid.UUID(device["id"]))  # check table
            from app.models.device import Device
            db_dev = await session.get(Device, uuid.UUID(device["id"]))
            db_dev.status = DeviceStatus.REVOKED
            await session.commit()

        res = await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )
        assert res.status_code == 403
        assert "not active" in res.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test Suite 2: Bus Latest Position Retrieval
# ---------------------------------------------------------------------------

class TestBusLatestLocationRetrieval:
    @pytest.mark.asyncio
    async def test_get_latest_bus_location_success(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        bus = transit_corridor["bus"]
        device = transit_corridor["device"]
        _, p_token = passenger_user_and_token

        # Ingest a coordinate
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9767,
                "longitude": 77.5713,
                "speed_kmh": 18.0,
                "heading_degrees": 90.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/bus/{bus['id']}/latest",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["bus_id"] == bus["id"]
        assert data["latitude"] == pytest.approx(12.9767)
        assert data["speed_kmh"] == 18.0
        assert data["heading_degrees"] == 90.0

    @pytest.mark.asyncio
    async def test_get_latest_bus_location_no_telemetry_returns_404(
        self, client: AsyncClient, admin_token: str, passenger_user_and_token
    ):
        _, p_token = passenger_user_and_token
        # Create a new bus with no telemetry
        bus_res = await client.post(
            "/api/v1/buses",
            json={"fleet_number": "KA-01-EMPTY-11", "registration_number": "KA01EMPTY11", "capacity": 40},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        new_bus = bus_res.json()

        res = await client.get(
            f"/api/v1/location/bus/{new_bus['id']}/latest",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 404
        assert "no location telemetry" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_get_latest_bus_location_nonexistent_bus_returns_404(
        self, client: AsyncClient, passenger_user_and_token
    ):
        _, p_token = passenger_user_and_token
        random_id = uuid.uuid4()
        res = await client.get(
            f"/api/v1/location/bus/{random_id}/latest",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 404

    @pytest.mark.asyncio
    async def test_unauthenticated_request_rejected(self, client: AsyncClient, transit_corridor):
        bus = transit_corridor["bus"]
        res = await client.get(f"/api/v1/location/bus/{bus['id']}/latest")
        assert res.status_code == 401


# ---------------------------------------------------------------------------
# Test Suite 3: Geodesic Route Corridor Positioning & Intelligence
# ---------------------------------------------------------------------------

class TestRouteCorridorMatchingAndIntelligence:
    @pytest.mark.asyncio
    async def test_bus_near_origin_stop(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]
        stops = transit_corridor["stops"]
        _, p_token = passenger_user_and_token

        # Ingest coordinate ~20m from Stop 1 (Majestic: 12.9767, 77.5713)
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9768,
                "longitude": 77.5714,
                "speed_kmh": 5.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nearest_stop_id"] == stops[0]["id"]
        assert data["nearest_stop_name"] == "Majestic Bus Station"
        assert data["current_stop_sequence"] == 1
        assert data["next_stop_id"] == stops[1]["id"]
        assert data["next_stop_name"] == "Corporation Circle"
        assert data["confidence"] == "HIGH"
        assert data["nearest_stop_distance_meters"] < 50.0

    @pytest.mark.asyncio
    async def test_bus_near_intermediate_stop(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]
        stops = transit_corridor["stops"]
        _, p_token = passenger_user_and_token

        # Ingest coordinate ~30m from Stop 2 (Corporation: 12.9667, 77.5870)
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9669,
                "longitude": 77.5872,
                "speed_kmh": 22.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nearest_stop_id"] == stops[1]["id"]
        assert data["nearest_stop_name"] == "Corporation Circle"
        assert data["current_stop_sequence"] == 2
        assert data["next_stop_id"] == stops[2]["id"]
        assert data["next_stop_name"] == "Lalbagh Main Gate"
        assert data["confidence"] == "HIGH"

    @pytest.mark.asyncio
    async def test_bus_near_terminal_stop_has_no_next_stop(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]
        stops = transit_corridor["stops"]
        _, p_token = passenger_user_and_token

        # Ingest coordinate ~20m from Stop 3 (Lalbagh: 12.9507, 77.5848)
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9508,
                "longitude": 77.5849,
                "speed_kmh": 0.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nearest_stop_id"] == stops[2]["id"]
        assert data["nearest_stop_name"] == "Lalbagh Main Gate"
        assert data["current_stop_sequence"] == 3
        assert data["next_stop_id"] is None
        assert data["next_stop_name"] is None
        assert data["confidence"] == "HIGH"

    @pytest.mark.asyncio
    async def test_bus_mid_corridor_medium_confidence(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]
        _, p_token = passenger_user_and_token

        # Ingest coordinate ~300m from Stop 2 (Corporation: 12.9667, 77.5870)
        # 12.9690, 77.5870 is approx 255 meters away
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 12.9690,
                "longitude": 77.5870,
                "speed_kmh": 40.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["confidence"] == "MEDIUM"
        assert 100.0 < data["nearest_stop_distance_meters"] <= 500.0

    @pytest.mark.asyncio
    async def test_bus_far_off_route_off_route_confidence(
        self, client: AsyncClient, transit_corridor, passenger_user_and_token
    ):
        device = transit_corridor["device"]
        trip = transit_corridor["trip"]
        _, p_token = passenger_user_and_token

        # Ingest coordinate far off the route corridor (> 15 km away, e.g. Yelahanka)
        await client.post(
            "/api/v1/location/ingest",
            json={
                "latitude": 13.1000,
                "longitude": 77.5900,
                "speed_kmh": 50.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            headers={"X-Device-Identifier": device["device_identifier"]},
        )

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["confidence"] == "OFF_ROUTE"
        assert data["nearest_stop_distance_meters"] > 1500.0

    @pytest.mark.asyncio
    async def test_trip_without_telemetry_returns_404(
        self, client: AsyncClient, admin_token: str, passenger_user_and_token, conductor_user_and_token
    ):
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        conductor, _ = conductor_user_and_token
        _, p_token = passenger_user_and_token

        # Create new bus, route, and trip without telemetry
        bus_res = await client.post(
            "/api/v1/buses",
            json={"fleet_number": "KA-01-NO-GPS", "registration_number": "KA01NOGPS", "capacity": 45},
            headers=admin_headers,
        )
        bus = bus_res.json()

        route_res = await client.post(
            "/api/v1/routes",
            json={"route_number": "NO-GPS-R", "name": "No GPS Route"},
            headers=admin_headers,
        )
        route = route_res.json()

        s_res = await client.post(
            "/api/v1/stops",
            json={"stop_code": "NOGPS-S1", "name": "Station A", "latitude": 12.98, "longitude": 77.59},
            headers=admin_headers,
        )
        s = s_res.json()
        await client.post(
            f"/api/v1/routes/{route['id']}/stops",
            json={"stop_id": s["id"], "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_headers,
        )

        trip_res = await client.post(
            "/api/v1/trips",
            json={
                "bus_id": bus["id"],
                "route_id": route["id"],
                "conductor_id": str(conductor.id),
                "scheduled_start": datetime.now(timezone.utc).isoformat(),
                "scheduled_end": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            },
            headers=admin_headers,
        )
        trip = trip_res.json()

        res = await client.get(
            f"/api/v1/location/trip/{trip['id']}/position",
            headers={"Authorization": f"Bearer {p_token}"},
        )
        assert res.status_code == 404
        assert "no location telemetry" in res.json()["detail"].lower()

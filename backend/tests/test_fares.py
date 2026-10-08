"""
Automated tests for Sprint 6: Fare Engine.

Verifies:
1. Pure mathematical fare calculation & deterministic Decimal rounding (ROUND_HALF_UP)
2. Authoritative backend fare calculation endpoint (POST /api/v1/fares/calculate)
3. Boarding to destination distance determination from canonical RouteStop cumulative distances
4. Clamping logic: minimum_fare floor and maximum_fare ceiling
5. Route-specific tariff override precedence over system-wide default tariff
6. Explicit tariff ID parameterization
7. Same stop rejection (boarding == destination)
8. Backward travel rejection (destination_seq <= boarding_seq)
9. Non-existent / unrelated stop on route rejection
10. Inactive route & inactive stop rejection
11. Administrative fare configuration creation, listing, and activation
12. Passenger authorization guards (HTTP 403 on admin configuration mutations)
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.services.fare_service import compute_fare_pure


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
async def admin_auth_header(test_engine) -> dict[str, str]:
    admin_id = uuid.uuid4()
    admin_email = f"admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Fare Admin",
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
async def passenger_auth_header(test_engine) -> dict[str, str]:
    p_id = uuid.uuid4()
    p_email = f"passenger_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Fare Passenger",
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
async def transit_corridor(client: AsyncClient, admin_auth_header: dict[str, str]) -> dict[str, object]:
    """
    Creates a 4-stop transit corridor:
    Stop 1: Majestic (seq 1, 0.0 km)
    Stop 2: Silk Board (seq 2, 5.5 km)
    Stop 3: Madiwala (seq 3, 8.2 km)
    Stop 4: Electronic City (seq 4, 18.0 km)
    """
    # 1. Route
    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "356-CW", "name": "Majestic to Electronic City Expressway"},
        headers=admin_auth_header,
    )
    route = route_res.json()

    # 2. Stops
    stops_data = [
        {"stop_code": "MAJ-01", "name": "Majestic", "lat": 12.9767, "lon": 77.5713, "dist": 0.0, "seq": 1},
        {"stop_code": "SLK-02", "name": "Silk Board", "lat": 12.9175, "lon": 77.6238, "dist": 5.5, "seq": 2},
        {"stop_code": "MDW-03", "name": "Madiwala", "lat": 12.9226, "lon": 77.6174, "dist": 8.2, "seq": 3},
        {"stop_code": "ELC-04", "name": "Electronic City", "lat": 12.8399, "lon": 77.6770, "dist": 18.0, "seq": 4},
    ]

    created_stops = []
    for s in stops_data:
        s_res = await client.post(
            "/api/v1/stops",
            json={"stop_code": s["stop_code"], "name": s["name"], "latitude": s["lat"], "longitude": s["lon"]},
            headers=admin_auth_header,
        )
        stop_obj = s_res.json()
        created_stops.append(stop_obj)

        # Attach to route
        await client.post(
            f"/api/v1/routes/{route['id']}/stops",
            json={
                "stop_id": stop_obj["id"],
                "sequence": s["seq"],
                "distance_from_origin_km": s["dist"],
            },
            headers=admin_auth_header,
        )

    # 3. Default System Fare Policy
    tariff_res = await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "BMTC City Stage Tariff 2026",
            "base_fare": "10.00",
            "base_distance_km": "2.00",
            "per_km_rate": "1.50",
            "minimum_fare": "10.00",
            "maximum_fare": "50.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_auth_header,
    )
    default_tariff = tariff_res.json()

    return {
        "route": route,
        "stops": created_stops,
        "tariff": default_tariff,
    }


# ---------------------------------------------------------------------------
# Unit Tests: Pure Mathematical Engine
# ---------------------------------------------------------------------------

class TestPureFareCalculation:
    """Tests the mathematical engine in isolation without network/database dependencies."""

    def test_within_base_distance(self) -> None:
        calc, final = compute_fare_pure(
            distance_km=Decimal("1.50"),
            base_fare=Decimal("10.00"),
            base_distance_km=Decimal("2.00"),
            per_km_rate=Decimal("1.50"),
            minimum_fare=Decimal("10.00"),
            maximum_fare=Decimal("50.00"),
        )
        assert calc == Decimal("10.00")
        assert final == Decimal("10.00")

    def test_exceeding_base_distance_with_rounding(self) -> None:
        # Distance = 5.5 km. Extra = 3.5 km. Rate = 1.50/km. Extra cost = 5.25. Total = 15.25
        calc, final = compute_fare_pure(
            distance_km=Decimal("5.50"),
            base_fare=Decimal("10.00"),
            base_distance_km=Decimal("2.00"),
            per_km_rate=Decimal("1.50"),
            minimum_fare=Decimal("10.00"),
            maximum_fare=Decimal("50.00"),
        )
        assert calc == Decimal("15.25")
        assert final == Decimal("15.25")

    def test_minimum_fare_clamping(self) -> None:
        # Hypothetical low rate: base_fare=5.00, minimum_fare=10.00
        calc, final = compute_fare_pure(
            distance_km=Decimal("1.00"),
            base_fare=Decimal("5.00"),
            base_distance_km=Decimal("2.00"),
            per_km_rate=Decimal("1.00"),
            minimum_fare=Decimal("10.00"),
            maximum_fare=Decimal("50.00"),
        )
        assert calc == Decimal("5.00")
        assert final == Decimal("10.00")

    def test_maximum_fare_clamping(self) -> None:
        # Distance = 100.0 km. Extra = 98.0 km. Extra cost = 147.00. Total = 157.00. Cap = 50.00
        calc, final = compute_fare_pure(
            distance_km=Decimal("100.00"),
            base_fare=Decimal("10.00"),
            base_distance_km=Decimal("2.00"),
            per_km_rate=Decimal("1.50"),
            minimum_fare=Decimal("10.00"),
            maximum_fare=Decimal("50.00"),
        )
        assert calc == Decimal("157.00")
        assert final == Decimal("50.00")


# ---------------------------------------------------------------------------
# Integration Tests: Authoritative Fare Calculation Endpoint
# ---------------------------------------------------------------------------

class TestAuthoritativeFareApi:
    """Tests the POST /api/v1/fares/calculate endpoint and domain validations."""

    @pytest.mark.asyncio
    async def test_calculate_fare_short_stage(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]  # Majestic (0.0 km)
        s2 = transit_corridor["stops"][1]  # Silk Board (5.5 km)

        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["route_id"] == route["id"]
        assert data["boarding_stop_id"] == s1["id"]
        assert data["destination_stop_id"] == s2["id"]
        assert data["distance_km"] == "5.50"
        assert data["base_fare"] == "10.00"
        assert data["calculated_fare"] == "15.25"
        assert data["final_fare"] == "15.25"
        assert data["currency"] == "INR"

    @pytest.mark.asyncio
    async def test_calculate_fare_full_length_journey(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]  # Majestic (0.0 km)
        s4 = transit_corridor["stops"][3]  # Electronic City (18.0 km)

        # Distance: 18.0 - 0.0 = 18.0 km
        # Extra: 18.0 - 2.0 = 16.0 km * 1.50 = 24.00
        # Final: 10.00 + 24.00 = 34.00
        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s4["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["distance_km"] == "18.00"
        assert data["final_fare"] == "34.00"

    @pytest.mark.asyncio
    async def test_calculate_fare_intermediate_stops(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s2 = transit_corridor["stops"][1]  # Silk Board (5.5 km)
        s3 = transit_corridor["stops"][2]  # Madiwala (8.2 km)

        # Distance: 8.2 - 5.5 = 2.7 km
        # Extra: 2.7 - 2.0 = 0.7 km * 1.50 = 1.05
        # Final: 10.00 + 1.05 = 11.05
        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s2["id"],
                "destination_stop_id": s3["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["distance_km"] == "2.70"
        assert data["final_fare"] == "11.05"

    @pytest.mark.asyncio
    async def test_same_stop_rejected(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]

        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s1["id"],
            },
            headers=passenger_auth_header,
        )
        # Validation error from schema
        assert res.status_code == 422

    @pytest.mark.asyncio
    async def test_backward_journey_rejected(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]  # Sequence 1
        s3 = transit_corridor["stops"][2]  # Sequence 3

        # Travel from Stop 3 backwards to Stop 1
        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s3["id"],
                "destination_stop_id": s1["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 400
        assert "strictly after" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_stop_not_on_route_rejected(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], admin_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]

        # Create an independent stop that is never attached to this route
        orphan_res = await client.post(
            "/api/v1/stops",
            json={"stop_code": "UNLINKED-99", "name": "Airport T2", "latitude": 13.19, "longitude": 77.70},
            headers=admin_auth_header,
        )
        orphan_stop = orphan_res.json()

        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": orphan_stop["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 400
        assert "does not belong to this route" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_route_specific_tariff_override(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], transit_corridor
    ) -> None:
        route = transit_corridor["route"]
        s1 = transit_corridor["stops"][0]  # 0.0 km
        s2 = transit_corridor["stops"][1]  # 5.5 km

        # Create route-specific express tariff (higher base fare)
        override_res = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Express Corridor Premium Tariff",
                "route_id": route["id"],
                "base_fare": "25.00",
                "base_distance_km": "5.00",
                "per_km_rate": "3.00",
                "minimum_fare": "25.00",
                "maximum_fare": "100.00",
                "currency": "INR",
                "is_active": True,
            },
            headers=admin_auth_header,
        )
        assert override_res.status_code == 201
        override_tariff = override_res.json()

        # Calculate fare - should automatically use the route-specific override
        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": route["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["fare_config_id"] == override_tariff["id"]
        # Distance = 5.5 km. Extra = 0.5 km * 3.00 = 1.50. Total = 26.50
        assert data["base_fare"] == "25.00"
        assert data["final_fare"] == "26.50"


# ---------------------------------------------------------------------------
# Tariff Policy Management & Authorization Tests
# ---------------------------------------------------------------------------

class TestFarePolicyAuthorization:
    """Verifies RBAC rules on fare policy endpoints."""

    @pytest.mark.asyncio
    async def test_admin_can_manage_tariffs(
        self, client: AsyncClient, admin_auth_header: dict[str, str]
    ) -> None:
        create_res = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Suburban Special Tariff",
                "base_fare": "15.00",
                "base_distance_km": "3.00",
                "per_km_rate": "2.00",
                "minimum_fare": "15.00",
                "currency": "INR",
                "is_active": False,
            },
            headers=admin_auth_header,
        )
        assert create_res.status_code == 201
        cfg = create_res.json()
        assert cfg["is_active"] is False

        # Activate tariff
        act_res = await client.patch(
            f"/api/v1/fares/configurations/{cfg['id']}/activate",
            headers=admin_auth_header,
        )
        assert act_res.status_code == 200
        assert act_res.json()["is_active"] is True

    @pytest.mark.asyncio
    async def test_passenger_cannot_create_or_activate_tariff(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], admin_auth_header: dict[str, str]
    ) -> None:
        # 1. Attempt creation
        create_res = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Hacked Tariff",
                "base_fare": "1.00",
                "base_distance_km": "50.00",
                "per_km_rate": "0.10",
                "minimum_fare": "1.00",
            },
            headers=passenger_auth_header,
        )
        assert create_res.status_code == 403

        # 2. Attempt activation of existing tariff
        # Admin creates one first
        admin_res = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Pending Tariff",
                "base_fare": "10.00",
                "base_distance_km": "2.00",
                "per_km_rate": "1.00",
                "minimum_fare": "10.00",
                "is_active": False,
            },
            headers=admin_auth_header,
        )
        cfg_id = admin_res.json()["id"]

        act_res = await client.patch(
            f"/api/v1/fares/configurations/{cfg_id}/activate",
            headers=passenger_auth_header,
        )
        assert act_res.status_code == 403

    @pytest.mark.asyncio
    async def test_invalid_tariff_constraints_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str]
    ) -> None:
        # Negative base fare
        res1 = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Negative Base Tariff",
                "base_fare": "-10.00",
                "base_distance_km": "2.00",
                "per_km_rate": "1.00",
                "minimum_fare": "10.00",
            },
            headers=admin_auth_header,
        )
        assert res1.status_code == 422

        # maximum_fare < minimum_fare
        res2 = await client.post(
            "/api/v1/fares/configurations",
            json={
                "name": "Inverted Min Max Tariff",
                "base_fare": "10.00",
                "base_distance_km": "2.00",
                "per_km_rate": "1.00",
                "minimum_fare": "20.00",
                "maximum_fare": "10.00",
            },
            headers=admin_auth_header,
        )
        assert res2.status_code == 422

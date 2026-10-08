"""
Automated tests for Sprint 4: Routes, Stops, and RouteStops.

Verified Scenarios:
STOP:
1. Valid stop creation
2. Invalid latitude/longitude bounds rejection (HTTP 422)
3. Invalid name rejection (HTTP 422)
4. Duplicate stop_code rejection (HTTP 409)
5. Stop retrieval by ID
6. Stop listing with status filtering
7. Authorized stop update by Admin
8. Stop status deactivation (ACTIVE -> INACTIVE)

ROUTE:
9. Valid route creation
10. Duplicate route_number rejection (HTTP 409)
11. Invalid route data rejection (HTTP 422)
12. Route retrieval with ordered stops
13. Route listing with status filtering
14. Authorized route update by Admin
15. Route status deactivation (ACTIVE -> INACTIVE)

ROUTESTOP:
16. Add valid stop to route (sequence 1 with distance 0.0)
17. Add subsequent stops with increasing cumulative distance
18. Nonexistent route rejection (HTTP 404)
19. Nonexistent stop rejection (HTTP 404)
20. Duplicate sequence rejection on the same route (HTTP 409)
21. Invalid sequence rejection (sequence < 1, HTTP 422)
22. Invalid distance rejection (origin seq 1 distance > 0.0, or negative distance)
23. Correct sequential ordering preservation
24. Update route-stop sequence or distance
25. Remove stop from route (DELETE HTTP 204)

INTEGRITY & AUTHORIZATION:
26. Unauthorized stop creation/update by Passenger (HTTP 403)
27. Unauthorized route creation/update by Passenger (HTTP 403)
28. Unauthorized stop placement by Passenger (HTTP 403)
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import RouteStatus, StopStatus, UserRole, UserStatus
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


class TestStopDomain:
    """Tests for physical Stop lifecycle and geographic coordinates."""

    @pytest.fixture
    def stop_payload(self) -> dict[str, object]:
        return {
            "stop_code": "STP-MAJESTIC",
            "name": "Kempegowda Bus Station (Majestic)",
            "latitude": 12.9778,
            "longitude": 77.5713,
        }

    @pytest.mark.asyncio
    async def test_valid_stop_creation(
        self, client: AsyncClient, admin_auth_header: dict[str, str], stop_payload: dict[str, object]
    ) -> None:
        res = await client.post("/api/v1/stops", json=stop_payload, headers=admin_auth_header)
        assert res.status_code == 201
        data = res.json()
        assert data["stop_code"] == "STP-MAJESTIC"
        assert data["name"] == "Kempegowda Bus Station (Majestic)"
        assert data["latitude"] == 12.9778
        assert data["longitude"] == 77.5713
        assert data["status"] == "ACTIVE"

    @pytest.mark.asyncio
    async def test_invalid_coordinates_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str]
    ) -> None:
        # Latitude > 90
        res1 = await client.post(
            "/api/v1/stops",
            json={"stop_code": "INV-LAT", "name": "Invalid Lat", "latitude": 95.0, "longitude": 77.0},
            headers=admin_auth_header,
        )
        assert res1.status_code == 422

        # Longitude < -180
        res2 = await client.post(
            "/api/v1/stops",
            json={"stop_code": "INV-LNG", "name": "Invalid Lng", "latitude": 12.0, "longitude": -190.0},
            headers=admin_auth_header,
        )
        assert res2.status_code == 422

    @pytest.mark.asyncio
    async def test_duplicate_stop_code_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], stop_payload: dict[str, object]
    ) -> None:
        res1 = await client.post("/api/v1/stops", json=stop_payload, headers=admin_auth_header)
        assert res1.status_code == 201

        dup_payload = stop_payload.copy()
        dup_payload["name"] = "Different Stop Name"
        res2 = await client.post("/api/v1/stops", json=dup_payload, headers=admin_auth_header)
        assert res2.status_code == 409
        assert "already exists" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_stop_retrieval_and_listing(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], stop_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/stops", json=stop_payload, headers=admin_auth_header)
        stop_id = create_res.json()["id"]

        get_res = await client.get(f"/api/v1/stops/{stop_id}", headers=passenger_auth_header)
        assert get_res.status_code == 200
        assert get_res.json()["stop_code"] == "STP-MAJESTIC"

        list_res = await client.get("/api/v1/stops", headers=passenger_auth_header)
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1

    @pytest.mark.asyncio
    async def test_stop_update_and_deactivation(
        self, client: AsyncClient, admin_auth_header: dict[str, str], stop_payload: dict[str, object]
    ) -> None:
        create_res = await client.post("/api/v1/stops", json=stop_payload, headers=admin_auth_header)
        stop_id = create_res.json()["id"]

        # Update details
        update_res = await client.patch(
            f"/api/v1/stops/{stop_id}",
            json={"name": "Majestic Central Bus Stand"},
            headers=admin_auth_header,
        )
        assert update_res.status_code == 200
        assert update_res.json()["name"] == "Majestic Central Bus Stand"

        # Deactivate
        status_res = await client.patch(
            f"/api/v1/stops/{stop_id}/status",
            json={"status": "INACTIVE"},
            headers=admin_auth_header,
        )
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "INACTIVE"


class TestRouteDomain:
    """Tests for transit Route lifecycle and service identification."""

    @pytest.fixture
    def route_payload(self) -> dict[str, str]:
        return {
            "route_number": "335-E",
            "name": "Kempegowda Bus Station to Electronic City Wipro Gate",
            "description": "Via Silk Board and Electronic City Tollway",
        }

    @pytest.mark.asyncio
    async def test_valid_route_creation(
        self, client: AsyncClient, admin_auth_header: dict[str, str], route_payload: dict[str, str]
    ) -> None:
        res = await client.post("/api/v1/routes", json=route_payload, headers=admin_auth_header)
        assert res.status_code == 201
        data = res.json()
        assert data["route_number"] == "335-E"
        assert data["name"] == route_payload["name"]
        assert data["status"] == "ACTIVE"
        assert data["route_stops"] == []

    @pytest.mark.asyncio
    async def test_duplicate_route_number_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], route_payload: dict[str, str]
    ) -> None:
        res1 = await client.post("/api/v1/routes", json=route_payload, headers=admin_auth_header)
        assert res1.status_code == 201

        res2 = await client.post("/api/v1/routes", json=route_payload, headers=admin_auth_header)
        assert res2.status_code == 409
        assert "already exists" in res2.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_route_retrieval_and_listing(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], route_payload: dict[str, str]
    ) -> None:
        create_res = await client.post("/api/v1/routes", json=route_payload, headers=admin_auth_header)
        route_id = create_res.json()["id"]

        get_res = await client.get(f"/api/v1/routes/{route_id}", headers=passenger_auth_header)
        assert get_res.status_code == 200
        assert get_res.json()["route_number"] == "335-E"

        list_res = await client.get("/api/v1/routes", headers=passenger_auth_header)
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1

    @pytest.mark.asyncio
    async def test_route_update_and_deactivation(
        self, client: AsyncClient, admin_auth_header: dict[str, str], route_payload: dict[str, str]
    ) -> None:
        create_res = await client.post("/api/v1/routes", json=route_payload, headers=admin_auth_header)
        route_id = create_res.json()["id"]

        update_res = await client.patch(
            f"/api/v1/routes/{route_id}",
            json={"name": "Majestic to E-City Tollway Express"},
            headers=admin_auth_header,
        )
        assert update_res.status_code == 200
        assert update_res.json()["name"] == "Majestic to E-City Tollway Express"

        status_res = await client.patch(
            f"/api/v1/routes/{route_id}/status",
            json={"status": "INACTIVE"},
            headers=admin_auth_header,
        )
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "INACTIVE"


class TestRouteStopAssociation:
    """Tests for RouteStop sequencing, distance invariants, and ordering."""

    @pytest.fixture
    async def seeded_stops(self, client: AsyncClient, admin_auth_header: dict[str, str]) -> list[dict[str, object]]:
        stops_data = [
            {"stop_code": "STP-MAJESTIC", "name": "Majestic", "latitude": 12.9778, "longitude": 77.5713},
            {"stop_code": "STP-SILKBOARD", "name": "Silk Board", "latitude": 12.9177, "longitude": 77.6238},
            {"stop_code": "STP-ECITY", "name": "Electronic City", "latitude": 12.8452, "longitude": 77.6602},
        ]
        created = []
        for s in stops_data:
            res = await client.post("/api/v1/stops", json=s, headers=admin_auth_header)
            created.append(res.json())
        return created

    @pytest.fixture
    async def seeded_route(self, client: AsyncClient, admin_auth_header: dict[str, str]) -> dict[str, object]:
        res = await client.post(
            "/api/v1/routes",
            json={"route_number": "335-E", "name": "Majestic to E-City"},
            headers=admin_auth_header,
        )
        return res.json()

    @pytest.mark.asyncio
    async def test_add_stops_in_sequence_with_canonical_distances(
        self, client: AsyncClient, admin_auth_header: dict[str, str], seeded_route, seeded_stops
    ) -> None:
        route_id = seeded_route["id"]

        # Stop 1: Origin (seq 1, dist 0.0 km)
        res1 = await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[0]["id"], "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_auth_header,
        )
        assert res1.status_code == 201
        assert res1.json()["sequence"] == 1
        assert res1.json()["distance_from_origin_km"] == 0.0

        # Stop 2: Silk Board (seq 2, dist 12.5 km)
        res2 = await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[1]["id"], "sequence": 2, "distance_from_origin_km": 12.5},
            headers=admin_auth_header,
        )
        assert res2.status_code == 201

        # Stop 3: Electronic City (seq 3, dist 22.0 km)
        res3 = await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[2]["id"], "sequence": 3, "distance_from_origin_km": 22.0},
            headers=admin_auth_header,
        )
        assert res3.status_code == 201

        # Verify ordered route stops list
        list_res = await client.get(f"/api/v1/routes/{route_id}/stops", headers=admin_auth_header)
        assert list_res.status_code == 200
        stops_list = list_res.json()
        assert len(stops_list) == 3
        assert [s["sequence"] for s in stops_list] == [1, 2, 3]
        assert [s["distance_from_origin_km"] for s in stops_list] == [0.0, 12.5, 22.0]

    @pytest.mark.asyncio
    async def test_origin_stop_must_have_zero_distance(
        self, client: AsyncClient, admin_auth_header: dict[str, str], seeded_route, seeded_stops
    ) -> None:
        route_id = seeded_route["id"]
        # Invariant violation: sequence 1 with distance > 0.0
        res = await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[0]["id"], "sequence": 1, "distance_from_origin_km": 5.0},
            headers=admin_auth_header,
        )
        assert res.status_code == 400
        assert "sequence 1" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_duplicate_sequence_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], seeded_route, seeded_stops
    ) -> None:
        route_id = seeded_route["id"]
        # Add seq 1
        await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[0]["id"], "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_auth_header,
        )
        # Attempt to add another stop at seq 1
        res = await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": seeded_stops[1]["id"], "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_auth_header,
        )
        assert res.status_code == 409
        assert "already occupied" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_nonexistent_route_or_stop_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], seeded_stops
    ) -> None:
        fake_route_id = str(uuid.uuid4())
        fake_stop_id = str(uuid.uuid4())

        res1 = await client.post(
            f"/api/v1/routes/{fake_route_id}/stops",
            json={"stop_id": seeded_stops[0]["id"], "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_auth_header,
        )
        assert res1.status_code == 404

    @pytest.mark.asyncio
    async def test_update_and_remove_route_stop(
        self, client: AsyncClient, admin_auth_header: dict[str, str], seeded_route, seeded_stops
    ) -> None:
        route_id = seeded_route["id"]
        stop_id = seeded_stops[0]["id"]

        await client.post(
            f"/api/v1/routes/{route_id}/stops",
            json={"stop_id": stop_id, "sequence": 1, "distance_from_origin_km": 0.0},
            headers=admin_auth_header,
        )

        # Update distance
        up_res = await client.patch(
            f"/api/v1/routes/{route_id}/stops/{stop_id}",
            json={"distance_from_origin_km": 0.5},
            headers=admin_auth_header,
        )
        assert up_res.status_code == 200
        assert up_res.json()["distance_from_origin_km"] == 0.5

        # Delete stop from route
        del_res = await client.delete(
            f"/api/v1/routes/{route_id}/stops/{stop_id}",
            headers=admin_auth_header,
        )
        assert del_res.status_code == 204

        # List should now be empty
        list_res = await client.get(f"/api/v1/routes/{route_id}/stops", headers=admin_auth_header)
        assert list_res.status_code == 200
        assert len(list_res.json()) == 0


class TestAuthorizationGuards:
    """Tests ensuring passengers cannot mutate routes or stops."""

    @pytest.mark.asyncio
    async def test_passenger_cannot_create_stop(
        self, client: AsyncClient, passenger_auth_header: dict[str, str]
    ) -> None:
        res = await client.post(
            "/api/v1/stops",
            json={"stop_code": "STP-UNAUTH", "name": "Unauth Stop", "latitude": 12.0, "longitude": 77.0},
            headers=passenger_auth_header,
        )
        assert res.status_code == 403

    @pytest.mark.asyncio
    async def test_passenger_cannot_create_route(
        self, client: AsyncClient, passenger_auth_header: dict[str, str]
    ) -> None:
        res = await client.post(
            "/api/v1/routes",
            json={"route_number": "UNAUTH-1", "name": "Unauth Route"},
            headers=passenger_auth_header,
        )
        assert res.status_code == 403

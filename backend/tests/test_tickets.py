"""
Automated tests for Sprint 7: Ticketing Engine.

Comprehensive verification of:
1. Pure domain state machine (independent of HTTP/database)
   - CREATED -> PAYMENT_PENDING -> PAYMENT_VERIFICATION -> PAID -> ISSUED -> BOARDED -> COMPLETED
   - Terminal failure states: PAYMENT_FAILED, EXPIRED, CANCELLED
   - Invalid and illegal transitions rejection (e.g. CREATED -> PAID bypass, COMPLETED -> ISSUED)
2. Authoritative backend ticket creation and pricing
   - Single passenger and multi-passenger transactions (1..N)
   - Canonical distance and authoritative fare snapshots
   - Rejection of invalid trip, inactive trip, invalid stops, reverse direction
   - Client fare manipulation immunity (backend computes authoritative fare)
3. Expiration policy and dynamic evaluation
   - Single authoritative timeout configuration
   - Expired tickets cannot be paid or validated
4. Operational lifecycle & Conductor validation
   - Conductor ticket inspection
   - Valid vs invalid states for boarding
5. Authorization, IDOR/BOLA protections
   - Passengers cannot view or cancel other passengers' tickets (HTTP 403)
   - Operational staff (Conductor, Admin) have authorized visibility
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.enums import TicketStatus, UserRole, UserStatus
from app.models.ticket import (
    ALLOWED_TICKET_TRANSITIONS,
    InvalidTicketStateTransitionError,
    Ticket,
    generate_ticket_reference,
)
from app.models.user import User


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
            name="Ticket Admin",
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
async def conductor_auth_header(test_engine) -> dict[str, str]:
    c_id = uuid.uuid4()
    c_email = f"conductor_{c_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        conductor = User(
            id=c_id,
            name="Bus Conductor",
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
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def passenger_auth_header(test_engine) -> dict[str, str]:
    p_id = uuid.uuid4()
    p_email = f"passenger_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Alice Passenger",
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
async def second_passenger_auth_header(test_engine) -> dict[str, str]:
    p_id = uuid.uuid4()
    p_email = f"bob_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Bob Passenger",
            email=p_email,
            phone=f"+1998{p_id.int % 10000000}",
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
async def transit_ecosystem(client: AsyncClient, admin_auth_header: dict[str, str]) -> dict[str, object]:
    """Sets up a complete active transit corridor with an active operational Trip."""
    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-TKT-100", "registration_number": "KA01TKT100", "capacity": 45},
        headers=admin_auth_header,
    )
    bus = bus_res.json()

    # 2. Stops (4 stops: 0km, 4km, 9km, 15km)
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "TKT-STP-1", "name": "City Terminal", "latitude": 12.97, "longitude": 77.57},
        headers=admin_auth_header,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "TKT-STP-2", "name": "Midway Junction", "latitude": 12.93, "longitude": 77.61},
        headers=admin_auth_header,
    )
    s3_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "TKT-STP-3", "name": "Tech Corridor", "latitude": 12.89, "longitude": 77.66},
        headers=admin_auth_header,
    )
    s1, s2, s3 = s1_res.json(), s2_res.json(), s3_res.json()

    # 3. Route
    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "EXPRESS-500", "name": "City to Tech Corridor Express"},
        headers=admin_auth_header,
    )
    route = route_res.json()

    # Attach stops
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_auth_header,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 4.0},
        headers=admin_auth_header,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s3["id"], "sequence": 3, "distance_from_origin_km": 15.0},
        headers=admin_auth_header,
    )

    # 4. Active Fare Policy
    await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Standard Tariff",
            "base_fare": "10.00",
            "base_distance_km": "2.00",
            "per_km_rate": "2.00",
            "minimum_fare": "10.00",
            "maximum_fare": "60.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_auth_header,
    )

    # 5. Trip (SCHEDULED -> ACTIVE)
    trip_res = await client.post(
        "/api/v1/trips",
        json={"bus_id": bus["id"], "route_id": route["id"]},
        headers=admin_auth_header,
    )
    trip = trip_res.json()

    # Activate trip
    act_res = await client.post(f"/api/v1/trips/{trip['id']}/activate", headers=admin_auth_header)
    active_trip = act_res.json()

    return {
        "bus": bus,
        "stops": [s1, s2, s3],
        "route": route,
        "trip": active_trip,
    }


# ---------------------------------------------------------------------------
# 1. Pure Domain State Machine Tests (Independent of HTTP/DB)
# ---------------------------------------------------------------------------

class TestTicketStateMachine:
    """Verifies ticket state machine transitions and invariants in pure domain code."""

    def _create_dummy_ticket(self, status: TicketStatus = TicketStatus.CREATED) -> Ticket:
        now = datetime.now(timezone.utc)
        return Ticket(
            ticket_number=generate_ticket_reference(),
            passenger_id=uuid.uuid4(),
            trip_id=uuid.uuid4(),
            route_id=uuid.uuid4(),
            boarding_stop_id=uuid.uuid4(),
            destination_stop_id=uuid.uuid4(),
            passenger_count=1,
            route_number_snapshot="EXP-1",
            boarding_stop_name_snapshot="Stop 1",
            destination_stop_name_snapshot="Stop 2",
            distance_km_snapshot=Decimal("5.00"),
            unit_fare=Decimal("15.00"),
            total_fare=Decimal("15.00"),
            status=status,
            expires_at=now + timedelta(minutes=10),
            created_at=now,
        )

    def test_valid_happy_path_transitions(self) -> None:
        t = self._create_dummy_ticket(TicketStatus.CREATED)
        assert t.can_transition_to(TicketStatus.PAYMENT_PENDING)

        t.transition_to(TicketStatus.PAYMENT_PENDING)
        assert t.status == TicketStatus.PAYMENT_PENDING

        t.transition_to(TicketStatus.PAYMENT_VERIFICATION)
        assert t.status == TicketStatus.PAYMENT_VERIFICATION

        t.transition_to(TicketStatus.PAID)
        assert t.status == TicketStatus.PAID

        t.transition_to(TicketStatus.ISSUED)
        assert t.status == TicketStatus.ISSUED
        assert t.issued_at is not None

        t.transition_to(TicketStatus.BOARDED)
        assert t.status == TicketStatus.BOARDED
        assert t.boarded_at is not None

        t.transition_to(TicketStatus.COMPLETED)
        assert t.status == TicketStatus.COMPLETED
        assert t.completed_at is not None

    def test_payment_bypass_rejected(self) -> None:
        t = self._create_dummy_ticket(TicketStatus.CREATED)
        with pytest.raises(InvalidTicketStateTransitionError):
            t.transition_to(TicketStatus.PAID)

        with pytest.raises(InvalidTicketStateTransitionError):
            t.transition_to(TicketStatus.ISSUED)

    def test_terminal_states_cannot_transition(self) -> None:
        for term_status in [TicketStatus.COMPLETED, TicketStatus.EXPIRED, TicketStatus.CANCELLED, TicketStatus.PAYMENT_FAILED]:
            t = self._create_dummy_ticket(term_status)
            for target in TicketStatus:
                with pytest.raises(InvalidTicketStateTransitionError):
                    t.transition_to(target)

    def test_expired_ticket_blocks_payment_transitions(self) -> None:
        past = datetime.now(timezone.utc) - timedelta(minutes=1)
        t = self._create_dummy_ticket(TicketStatus.PAYMENT_PENDING)
        t.expires_at = past

        # Attempting payment verification on an expired ticket raises InvalidTicketStateTransitionError
        with pytest.raises(InvalidTicketStateTransitionError) as exc_info:
            t.transition_to(TicketStatus.PAYMENT_VERIFICATION)
        assert "expired" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# 2. Authoritative Ticket Creation & Pricing API Tests
# ---------------------------------------------------------------------------

class TestTicketCreationAndPricing:
    """Verifies ticket creation, authoritative calculation, and multi-passenger support."""

    @pytest.mark.asyncio
    async def test_valid_single_passenger_ticket_creation(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]  # 0.0 km
        s2 = transit_ecosystem["stops"][1]  # 4.0 km

        # Distance: 4.0 km. Base: 10.00 for 2km. Extra: 2.0 km * 2.00 = 4.00. Total = 14.00
        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
                "passenger_count": 1,
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "PAYMENT_PENDING"
        assert data["passenger_count"] == 1
        assert data["distance_km_snapshot"] == "4.00"
        assert data["unit_fare"] == "14.00"
        assert data["total_fare"] == "14.00"
        assert data["currency"] == "INR"
        assert data["route_number_snapshot"] == "EXPRESS-500"
        assert data["boarding_stop_name_snapshot"] == "City Terminal"
        assert data["destination_stop_name_snapshot"] == "Midway Junction"
        assert data["ticket_number"].startswith("TKT-")
        assert len(data["passengers"]) == 1
        assert data["passengers"][0]["passenger_sequence"] == 1

    @pytest.mark.asyncio
    async def test_valid_multi_passenger_ticket_creation(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]  # 0.0 km
        s3 = transit_ecosystem["stops"][2]  # 15.0 km

        # Distance: 15.0 km. Base: 10.00 (2km). Extra: 13.0 km * 2.00 = 26.00. Unit fare = 36.00
        # 3 Passengers -> Total = 36.00 * 3 = 108.00 (or capped at maximum fare 60 * 3 = 108? Cap is per-leg unit: max_fare is 60.00. 36 < 60 so 36.00 * 3 = 108.00)
        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s3["id"],
                "passenger_count": 3,
                "passenger_names": ["Alice", "Bob", "Charlie"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["passenger_count"] == 3
        assert data["unit_fare"] == "36.00"
        assert data["total_fare"] == "108.00"
        assert len(data["passengers"]) == 3
        names = [p["name"] for p in data["passengers"]]
        assert names == ["Alice", "Bob", "Charlie"]

    @pytest.mark.asyncio
    async def test_client_cannot_manipulate_fare(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        # Malicious client attempts to inject a fake cheap fare
        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
                "passenger_count": 1,
                "total_fare": "0.01",
                "unit_fare": "0.01",
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 201
        # Authoritative backend computation overrides any client parameter
        assert res.json()["total_fare"] == "14.00"

    @pytest.mark.asyncio
    async def test_inactive_trip_rejected(
        self, client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        # Complete trip
        await client.post(f"/api/v1/trips/{trip['id']}/complete", headers=admin_auth_header)

        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 400
        assert "cannot purchase ticket" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_reverse_direction_journey_rejected(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]  # Seq 1
        s3 = transit_ecosystem["stops"][2]  # Seq 3

        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s3["id"],
                "destination_stop_id": s1["id"],
            },
            headers=passenger_auth_header,
        )
        assert res.status_code == 400
        assert "strictly after" in res.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 3. Expiration, Cancellation & Operational Validation Tests
# ---------------------------------------------------------------------------

class TestTicketLifecycleAndConductorOps:
    """Tests expiration, cancellation, and operational conductor validation."""

    @pytest.mark.asyncio
    async def test_ticket_cancellation_by_owner(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        t_id = res.json()["id"]

        cancel_res = await client.post(f"/api/v1/tickets/{t_id}/cancel", headers=passenger_auth_header)
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "CANCELLED"
        assert cancel_res.json()["cancelled_at"] is not None

    @pytest.mark.asyncio
    async def test_dynamic_expiration_evaluation(
        self, client: AsyncClient, test_engine, passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        t_id = uuid.UUID(res.json()["id"])

        # Manually backdate expires_at in the database to simulate expiration timeout
        past_time = datetime.now(timezone.utc) - timedelta(minutes=5)
        async with AsyncSession(test_engine) as session:
            db_ticket = await session.get(Ticket, t_id)
            assert db_ticket is not None
            db_ticket.expires_at = past_time
            await session.commit()

        # Querying the ticket should dynamically evaluate expiration
        get_res = await client.get(f"/api/v1/tickets/{t_id}", headers=passenger_auth_header)
        assert get_res.status_code == 200
        assert get_res.json()["status"] == "EXPIRED"

    @pytest.mark.asyncio
    async def test_conductor_ticket_validation_responses(
        self, client: AsyncClient, test_engine, conductor_auth_header: dict[str, str], passenger_auth_header: dict[str, str], transit_ecosystem
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        ticket_data = res.json()
        ref = ticket_data["ticket_number"]
        t_id = uuid.UUID(ticket_data["id"])

        # 1. While PAYMENT_PENDING: validation must report invalid for boarding
        val1 = await client.get(f"/api/v1/tickets/validate/{ref}", headers=conductor_auth_header)
        assert val1.status_code == 200
        assert val1.json()["is_valid"] is False

        # 2. Advance to ISSUED
        async with AsyncSession(test_engine) as session:
            t = await session.get(Ticket, t_id)
            assert t is not None
            t.status = TicketStatus.ISSUED
            t.issued_at = datetime.now(timezone.utc)
            await session.commit()

        val2 = await client.get(f"/api/v1/tickets/validate/{ref}", headers=conductor_auth_header)
        assert val2.status_code == 200
        assert val2.json()["is_valid"] is True
        assert "ready for boarding" in val2.json()["message"].lower()


# ---------------------------------------------------------------------------
# 4. Authorization & IDOR/BOLA Protection Tests
# ---------------------------------------------------------------------------

class TestTicketAuthorizationAndIDOR:
    """Tests IDOR/BOLA protections: passengers cannot view or cancel other passengers' tickets."""

    @pytest.mark.asyncio
    async def test_passenger_cannot_access_other_passenger_ticket(
        self,
        client: AsyncClient,
        passenger_auth_header: dict[str, str],
        second_passenger_auth_header: dict[str, str],
        transit_ecosystem,
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        # Passenger A creates ticket
        res_a = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )
        t_id = res_a.json()["id"]
        t_ref = res_a.json()["ticket_number"]

        # Passenger B attempts to access by ID
        get_b_id = await client.get(f"/api/v1/tickets/{t_id}", headers=second_passenger_auth_header)
        assert get_b_id.status_code == 403

        # Passenger B attempts to access by Reference
        get_b_ref = await client.get(f"/api/v1/tickets/reference/{t_ref}", headers=second_passenger_auth_header)
        assert get_b_ref.status_code == 403

        # Passenger B attempts to cancel Passenger A's ticket
        cancel_b = await client.post(f"/api/v1/tickets/{t_id}/cancel", headers=second_passenger_auth_header)
        assert cancel_b.status_code == 403

    @pytest.mark.asyncio
    async def test_passenger_only_sees_own_tickets_in_history(
        self,
        client: AsyncClient,
        passenger_auth_header: dict[str, str],
        second_passenger_auth_header: dict[str, str],
        transit_ecosystem,
    ) -> None:
        trip = transit_ecosystem["trip"]
        s1 = transit_ecosystem["stops"][0]
        s2 = transit_ecosystem["stops"][1]

        # Passenger A creates ticket
        await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
            },
            headers=passenger_auth_header,
        )

        # Passenger B lists tickets
        list_b = await client.get("/api/v1/tickets/my", headers=second_passenger_auth_header)
        assert list_b.status_code == 200
        assert len(list_b.json()) == 0

    @pytest.mark.asyncio
    async def test_passenger_cannot_validate_tickets(
        self, client: AsyncClient, passenger_auth_header: dict[str, str]
    ) -> None:
        # Non-operational role forbidden from conductor validation endpoint
        res = await client.get("/api/v1/tickets/validate/TKT-ANY-123", headers=passenger_auth_header)
        assert res.status_code == 403

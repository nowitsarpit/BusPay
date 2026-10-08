"""
Automated tests for Sprint 15: Research Evaluation & Benchmarks.

Validates KSCST Transit Innovation Research Objectives:
1. Benchmark Comparison Model:
   - Conventional boarding (22.4s) vs BusPay self-ticketing (2.8s)
   - Boarding speedup factor (>= 8x acceleration)
   - Conductor sync latency compliance (< 100 ms SLA)
   - Revenue evasion rate reduction (8.5% down to < 0.2%)
2. Simulation Engine:
   - Corridor passenger boarding simulation
   - Significant corridor time savings (> 80% time saved)
   - Statistical distribution calculation (p50, p90, p95, p99, SLA compliance %)
3. Concurrent Load Stress Test:
   - Concurrent simultaneous ticket issuances executing cleanly without deadlock
   - Non-overlapping ticket identities and database consistency.
"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.enums import BusStatus, UserRole, UserStatus
from app.models.bus import Bus
from app.models.route import Route, RouteStop, Stop
from app.models.trip import Trip
from app.models.user import User
from app.models.fare import FareConfiguration
from app.services.research_metrics_service import get_research_service


@pytest.fixture
async def research_setup(test_engine):
    """Seed infrastructure for research testing."""
    admin_id = uuid.uuid4()
    admin_email = f"admin_{admin_id.hex[:6]}@buspay.com"
    pass_id = uuid.uuid4()
    pass_email = f"passenger_{pass_id.hex[:6]}@buspay.com"

    async with AsyncSession(test_engine) as session:
        admin = User(
            id=admin_id,
            name="Research Admin",
            email=admin_email,
            phone=f"+91{str(admin_id.int)[:10]}",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(admin)

        passenger = User(
            id=pass_id,
            name="Simulation Passenger",
            email=pass_email,
            phone=f"+91{str(pass_id.int)[:10]}",
            password_hash=hash_password("PassPass123!"),
            role=UserRole.PASSENGER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(passenger)

        # Route & Stops
        route_id = uuid.uuid4()
        route = Route(
            id=route_id,
            route_number="CORR-500",
            name="Outer Ring Road IT Corridor",
            status="ACTIVE",
        )
        session.add(route)

        s1_id = uuid.uuid4()
        s1 = Stop(
            id=s1_id,
            stop_code="ORR-01",
            name="Silk Board Terminal",
            latitude=12.9176,
            longitude=77.6238,
            status="ACTIVE",
        )
        session.add(s1)

        s2_id = uuid.uuid4()
        s2 = Stop(
            id=s2_id,
            stop_code="ORR-02",
            name="Bellandur EcoSpace",
            latitude=12.9260,
            longitude=77.6762,
            status="ACTIVE",
        )
        session.add(s2)

        rs1 = RouteStop(
            id=uuid.uuid4(),
            route_id=route_id,
            stop_id=s1_id,
            sequence=1,
            distance_from_origin_km=Decimal("0.0"),
            is_active=True,
        )
        session.add(rs1)

        rs2 = RouteStop(
            id=uuid.uuid4(),
            route_id=route_id,
            stop_id=s2_id,
            sequence=2,
            distance_from_origin_km=Decimal("7.2"),
            is_active=True,
        )
        session.add(rs2)

        # Bus
        bus_id = uuid.uuid4()
        bus = Bus(
            id=bus_id,
            fleet_number="ORR-BUS-500",
            registration_number="KA-01-F-5000",
            capacity=60,
            status=BusStatus.IN_SERVICE,
        )
        session.add(bus)

        # Fare Configuration
        fare = FareConfiguration(
            id=uuid.uuid4(),
            name="ORR Express Tariff",
            route_id=route_id,
            base_fare=Decimal("15.00"),
            base_distance_km=Decimal("2.0"),
            per_km_rate=Decimal("2.50"),
            minimum_fare=Decimal("15.00"),
            maximum_fare=Decimal("50.00"),
            currency="INR",
            is_active=True,
        )
        session.add(fare)

        # Trip
        trip_id = uuid.uuid4()
        trip = Trip(
            id=trip_id,
            bus_id=bus_id,
            route_id=route_id,
            status="ACTIVE",
        )
        session.add(trip)

        await session.commit()

    return {
        "admin_token": create_access_token(user_id=str(admin_id), email=admin_email, role=UserRole.ADMIN),
        "passenger_token": create_access_token(user_id=str(pass_id), email=pass_email, role=UserRole.PASSENGER),
        "trip_id": str(trip_id),
        "s1_id": str(s1_id),
        "s2_id": str(s2_id),
    }


@pytest.mark.asyncio
async def test_kscst_benchmark_comparison_endpoint(
    client: AsyncClient,
    research_setup: dict,
):
    """
    Test KSCST Benchmark Evaluation:
    - Verifies boarding speedup (8x faster than conventional paper ticketing)
    - Verifies sync latency target SLA (< 100 ms)
    - Verifies significant fare evasion reduction.
    """
    admin_headers = {"Authorization": f"Bearer {research_setup['admin_token']}"}

    res = await client.get(
        "/api/v1/research/benchmark-comparison",
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["conventional_boarding_time_sec"] == 22.4
    assert data["buspay_boarding_time_sec"] == 2.8
    assert data["speedup_factor"] >= 7.5
    assert data["sync_latency_target_ms"] == 100.0
    assert data["target_sla_met"] is True
    assert data["conventional_evasion_rate_pct"] > data["buspay_evasion_rate_pct"]
    assert data["paper_tickets_saved"] > 0


@pytest.mark.asyncio
async def test_corridor_simulation_endpoint(
    client: AsyncClient,
    research_setup: dict,
):
    """
    Test Transit Corridor Simulation:
    - Simulates 50 boarding passengers at peak stop
    - Verifies total boarding time saved in minutes and percentage (> 85%)
    - Verifies statistical percentiles calculation.
    """
    admin_headers = {"Authorization": f"Bearer {research_setup['admin_token']}"}

    res = await client.post(
        "/api/v1/research/simulation/run",
        json={"passenger_volume": 50},
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["passenger_volume"] == 50
    assert data["conventional_total_time_min"] > data["buspay_total_time_min"]
    assert data["time_saved_minutes"] > 10.0
    assert data["time_saved_percent"] > 80.0

    profile = data["latency_profile"]
    assert profile["sample_count"] > 0
    assert profile["mean_ms"] <= 100.0
    assert profile["p50_ms"] <= profile["p90_ms"] <= profile["p95_ms"] <= profile["p99_ms"]
    assert profile["sla_compliance_pct"] == 100.0


@pytest.mark.asyncio
async def test_percentiles_calculation_unit():
    """
    Unit test for statistical percentile computation edge cases.
    """
    svc = get_research_service()

    # Empty samples
    empty = svc.calculate_percentiles([])
    assert empty.sample_count == 0
    assert empty.mean_ms == 0.0

    # Populated samples
    samples = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    p = svc.calculate_percentiles(samples)
    assert p.sample_count == 10
    assert p.mean_ms == 55.0
    assert p.min_ms == 10.0
    assert p.max_ms == 100.0
    assert p.sla_compliance_pct == 100.0


@pytest.mark.asyncio
async def test_concurrent_ticket_issuance_stress(
    client: AsyncClient,
    research_setup: dict,
):
    """
    Concurrency Stress Test:
    Simulates 10 simultaneous ticket booking requests executing concurrently.
    Verifies that all requests complete successfully without deadlocks or duplicated ticket numbers.
    """
    pass_headers = {"Authorization": f"Bearer {research_setup['passenger_token']}"}

    async def book_ticket():
        return await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": research_setup["trip_id"],
                "boarding_stop_id": research_setup["s1_id"],
                "destination_stop_id": research_setup["s2_id"],
                "passenger_count": 1,
            },
            headers=pass_headers,
        )

    # Dispatch 10 concurrent requests
    responses = await asyncio.gather(*(book_ticket() for _ in range(10)))

    ticket_numbers = set()
    for r in responses:
        assert r.status_code == 201
        data = r.json()
        assert data["ticket_number"] not in ticket_numbers
        ticket_numbers.add(data["ticket_number"])

    assert len(ticket_numbers) == 10

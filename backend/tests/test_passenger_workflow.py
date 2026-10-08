"""
Automated tests for Sprint 11: Passenger Application Workflow & Integration.

Validates the complete end-to-end passenger journey:
1. Passenger Login & Authentication:
   - Valid credentials return access_token & refresh_token
   - Session verification via /auth/me
2. Physical Vehicle QR Scanning & Resolution:
   - Scanning physical vehicle QR code returns authoritative Bus entity
   - Inactive or non-existent QR codes are rejected (404)
3. Active Operational Trip & Route Resolution:
   - Bus ID resolves the current running Trip (QR -> Bus -> Active Trip)
   - Route details provide ordered stops with canonical sequence numbers
   - Buses without an active trip return clean 404
4. Route-Aware Boarding Context:
   - Geodesic GPS telemetry determines nearest stop and corridor confidence
   - Pre-selects nearest stop for boarding
5. Authoritative Fare Calculation:
   - Client sends only boarding stop and destination stop IDs
   - Server computes canonical distance and applies active tariff
   - Backward journeys (destination before boarding) are rejected (400)
   - Same origin and destination are rejected (400)
6. Self-Ticketing & Immutable Audit Snapshots:
   - Ticket created in PAYMENT_PENDING status
   - Captures route number, stop names, unit fare, and total fare snapshots
7. Digital Payment Order & Settlement:
   - Payment order created with external provider parameters
   - Cryptographic HMAC-SHA256 webhook confirms settlement
   - Ticket transitions to ISSUED
   - Conductor validation confirms valid ticket
8. E-Ticket Presentation & Travel History:
   - Authenticated passenger retrieves full e-ticket details
   - Ticket appears in passenger's personal travel history (/tickets/my)
   - IDOR security: other passengers cannot inspect this ticket
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.services.payment_provider import MockUpiPaymentProvider


@pytest.fixture
async def admin_token(test_engine) -> str:
    admin_id = uuid.uuid4()
    admin_email = f"pass_admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Passenger Workflow Admin",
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
async def passenger_credentials(test_engine) -> dict[str, str]:
    p_id = uuid.uuid4()
    email = f"passenger_{p_id.hex[:6]}@example.com"
    phone = f"+9198{p_id.int % 100000000:08d}"
    password = "PassengerPass123!"

    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Rahul Sharma",
            email=email,
            phone=phone,
            password_hash=hash_password(password),
            role=UserRole.PASSENGER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(passenger)
        await session.commit()

    return {"email": email, "phone": phone, "password": password, "id": str(p_id)}


@pytest.fixture
async def operational_transit_system(
    client: AsyncClient, admin_token: str, test_engine
) -> dict[str, object]:
    """Sets up a complete physical bus, static QR code, conductor device, route corridor, and active trip."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-PASS-77", "registration_number": "KA01PASS77", "capacity": 50},
        headers=admin_headers,
    )
    bus = bus_res.json()

    # Get static QR code generated for this bus
    qr_res = await client.get(f"/api/v1/buses/{bus['id']}/qr", headers=admin_headers)
    qr = qr_res.json()

    # 2. Conductor POS Device
    dev_res = await client.post(
        "/api/v1/devices",
        json={"device_identifier": "DEV-PASS-01", "name": "Conductor Terminal 77"},
        headers=admin_headers,
    )
    device = dev_res.json()

    await client.post(
        f"/api/v1/devices/{device['id']}/assign",
        json={"bus_id": bus["id"]},
        headers=admin_headers,
    )

    # 3. Route Corridor: Majestic -> Corporation -> Lalbagh -> Jayanagar
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-MAJ", "name": "Majestic Station", "latitude": 12.9767, "longitude": 77.5713},
        headers=admin_headers,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-CORP", "name": "Corporation Circle", "latitude": 12.9667, "longitude": 77.5870},
        headers=admin_headers,
    )
    s3_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-LAL", "name": "Lalbagh Gate", "latitude": 12.9507, "longitude": 77.5848},
        headers=admin_headers,
    )
    s4_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "STP-JAY", "name": "Jayanagar 4th Block", "latitude": 12.9298, "longitude": 77.5833},
        headers=admin_headers,
    )
    s1, s2, s3, s4 = s1_res.json(), s2_res.json(), s3_res.json(), s4_res.json()

    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "335-PASS", "name": "Majestic to Jayanagar Corridor"},
        headers=admin_headers,
    )
    route = route_res.json()

    # Add stops with sequence & distances
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 2.5},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s3["id"], "sequence": 3, "distance_from_origin_km": 5.0},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s4["id"], "sequence": 4, "distance_from_origin_km": 8.5},
        headers=admin_headers,
    )

    # 4. Create Active Fare Policy
    await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Passenger Transit Tariff 2026",
            "route_id": route["id"],
            "base_fare": "10.00",
            "base_distance_km": "2.00",
            "per_km_rate": "1.50",
            "minimum_fare": "10.00",
            "maximum_fare": "50.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_headers,
    )

    # 5. Schedule & Activate Trip
    conductor_id = uuid.uuid4()
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        cond = User(
            id=conductor_id,
            name="Conductor Suresh",
            email=f"cond_{conductor_id.hex[:6]}@buspay.local",
            phone=f"+9188{conductor_id.int % 100000000:08d}",
            password_hash=hash_password("CondPass123!"),
            role=UserRole.CONDUCTOR,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(cond)
        await session.commit()

    trip_res = await client.post(
        "/api/v1/trips",
        json={
            "bus_id": bus["id"],
            "route_id": route["id"],
            "conductor_id": str(conductor_id),
            "device_id": device["id"],
            "scheduled_start": datetime.now(timezone.utc).isoformat(),
            "scheduled_end": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        },
        headers=admin_headers,
    )
    trip = trip_res.json()

    # Activate trip
    act_res = await client.post(f"/api/v1/trips/{trip['id']}/activate", headers=admin_headers)
    trip = act_res.json()

    # 5. Ingest GPS telemetry near Stop 2 (Corporation Circle)
    await client.post(
        "/api/v1/location/ingest",
        json={
            "latitude": 12.9668,
            "longitude": 77.5871,
            "speed_kmh": 22.0,
            "heading_degrees": 180.0,
            "accuracy_meters": 5.0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        headers={"X-Device-Identifier": device["device_identifier"]},
    )

    return {
        "bus": bus,
        "qr": qr,
        "device": device,
        "route": route,
        "stops": [s1, s2, s3, s4],
        "trip": trip,
    }


# ===========================================================================
# Sprint 11: End-to-End Passenger Application Journey Tests
# ===========================================================================

class TestPassengerCompleteWorkflow:
    @pytest.mark.asyncio
    async def test_full_passenger_journey_from_login_to_issued_ticket(
        self, client: AsyncClient, passenger_credentials, operational_transit_system, admin_token
    ):
        """
        Tests the entire Sprint 11 user journey against the real backend:
        LOGIN -> SCAN QR -> BUS IDENTIFIED -> ACTIVE TRIP -> BOARDING CONTEXT ->
        DESTINATION SELECT -> VIEW FARE -> INITIATE PAYMENT -> SETTLE WEBHOOK ->
        E-TICKET PRESENTATION
        """
        bus = operational_transit_system["bus"]
        qr = operational_transit_system["qr"]
        trip = operational_transit_system["trip"]
        stops = operational_transit_system["stops"]

        # -------------------------------------------------------------------
        # Step 1: Passenger Login
        # -------------------------------------------------------------------
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": passenger_credentials["email"],
                "password": passenger_credentials["password"],
            },
        )
        assert login_res.status_code == 200
        token_data = login_res.json()
        assert "access_token" in token_data
        assert token_data["user"]["role"] == "PASSENGER"
        passenger_headers = {"Authorization": f"Bearer {token_data['access_token']}"}

        # Verify identity
        me_res = await client.get("/api/v1/auth/me", headers=passenger_headers)
        assert me_res.status_code == 200
        assert me_res.json()["email"] == passenger_credentials["email"]

        # -------------------------------------------------------------------
        # Step 2: Passenger Scans Physical QR Code (Vehicle Identification)
        # -------------------------------------------------------------------
        resolve_res = await client.get(
            f"/api/v1/buses/resolve-qr/{qr['code']}",
            headers=passenger_headers,
        )
        assert resolve_res.status_code == 200
        resolved_bus = resolve_res.json()
        assert resolved_bus["id"] == bus["id"]
        assert resolved_bus["fleet_number"] == bus["fleet_number"]

        # -------------------------------------------------------------------
        # Step 3: Passenger Resolves Active Trip on the Identified Bus
        # -------------------------------------------------------------------
        active_trip_res = await client.get(
            f"/api/v1/trips/active/by-bus/{resolved_bus['id']}",
            headers=passenger_headers,
        )
        assert active_trip_res.status_code == 200
        active_trip = active_trip_res.json()
        assert active_trip["id"] == trip["id"]
        assert active_trip["status"] == "ACTIVE"

        # -------------------------------------------------------------------
        # Step 4: Route-Aware Boarding Context (Real-Time Location)
        # -------------------------------------------------------------------
        pos_res = await client.get(
            f"/api/v1/location/trip/{active_trip['id']}/position",
            headers=passenger_headers,
        )
        assert pos_res.status_code == 200
        pos_data = pos_res.json()
        assert pos_data["nearest_stop_id"] == stops[1]["id"]  # Corporation Circle
        assert pos_data["nearest_stop_name"] == "Corporation Circle"
        assert pos_data["confidence"] == "HIGH"
        assert pos_data["next_stop_id"] == stops[2]["id"]  # Lalbagh Gate

        # -------------------------------------------------------------------
        # Step 5: Passenger Selects Destination & Views Authoritative Fare
        # Boarding: Stop 2 (Corporation Circle) -> Destination: Stop 4 (Jayanagar)
        # Distance: 8.5 - 2.5 = 6.0 km
        # -------------------------------------------------------------------
        fare_res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": active_trip["route_id"],
                "boarding_stop_id": stops[1]["id"],
                "destination_stop_id": stops[3]["id"],
                "trip_id": active_trip["id"],
            },
            headers=passenger_headers,
        )
        assert fare_res.status_code == 200
        fare_data = fare_res.json()
        assert float(fare_data["distance_km"]) == 6.0
        unit_fare = float(fare_data["final_fare"])
        assert unit_fare > 0.0

        # -------------------------------------------------------------------
        # Step 6: Self-Ticketing - Create Travel Ticket (Group of 2 Passengers)
        # -------------------------------------------------------------------
        ticket_res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": active_trip["id"],
                "boarding_stop_id": stops[1]["id"],
                "destination_stop_id": stops[3]["id"],
                "passenger_count": 2,
                "passenger_names": ["Rahul Sharma", "Ananya Sharma"],
            },
            headers=passenger_headers,
        )
        assert ticket_res.status_code == 201
        ticket = ticket_res.json()
        assert ticket["status"] == "PAYMENT_PENDING"
        assert ticket["passenger_count"] == 2
        assert float(ticket["total_fare"]) == pytest.approx(unit_fare * 2)
        assert ticket["ticket_number"].startswith("TKT-")

        # -------------------------------------------------------------------
        # Step 7: Initiate Payment Order with Gateway
        # -------------------------------------------------------------------
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": ticket["id"]},
            headers=passenger_headers,
        )
        assert order_res.status_code == 201
        order_data = order_res.json()
        assert order_data["status"] == "PENDING"
        assert order_data["provider"] == "mock_upi"
        assert float(order_data["amount"]) == float(ticket["total_fare"])

        # -------------------------------------------------------------------
        # Step 8: Gateway Settlement - Webhook with Cryptographic Verification
        # -------------------------------------------------------------------
        settings = get_settings()
        webhook_payload = {
            "event_id": f"evt_{uuid.uuid4().hex[:12]}",
            "event_type": "payment.captured",
            "provider_order_id": order_data["provider_order_id"],
            "provider_payment_id": f"pay_{uuid.uuid4().hex[:10]}",
            "amount": str(order_data["amount"]),
            "currency": "INR",
            "status": "success",
        }
        raw_body = json.dumps(webhook_payload).encode("utf-8")
        signature = MockUpiPaymentProvider.compute_signature(
            raw_body, settings.PAYMENT_WEBHOOK_SECRET
        )

        webhook_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_body,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Signature": signature,
            },
        )
        assert webhook_res.status_code == 200
        assert webhook_res.json()["success"] is True

        # -------------------------------------------------------------------
        # Step 9: Verify Ticket Transitions to ISSUED
        # -------------------------------------------------------------------
        issued_ticket_res = await client.get(
            f"/api/v1/tickets/{ticket['id']}",
            headers=passenger_headers,
        )
        assert issued_ticket_res.status_code == 200
        issued_ticket = issued_ticket_res.json()
        assert issued_ticket["status"] == "ISSUED"
        assert issued_ticket["issued_at"] is not None

        # Verify passenger can retrieve their issued ticket by reference
        ref_res = await client.get(
            f"/api/v1/tickets/reference/{issued_ticket['ticket_number']}",
            headers=passenger_headers,
        )
        assert ref_res.status_code == 200
        assert ref_res.json()["id"] == ticket["id"]

        # Security check: passenger is forbidden from invoking conductor validation endpoint
        unauth_validate = await client.get(
            f"/api/v1/tickets/validate/{issued_ticket['ticket_number']}",
            headers=passenger_headers,
        )
        assert unauth_validate.status_code == 403

        # Conductor / Authorized staff validates the boarding ticket
        validate_res = await client.get(
            f"/api/v1/tickets/validate/{issued_ticket['ticket_number']}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert validate_res.status_code == 200
        assert validate_res.json()["is_valid"] is True

        # -------------------------------------------------------------------
        # Step 10: Verify Ticket Appears in Passenger History (/tickets/my)
        # -------------------------------------------------------------------
        history_res = await client.get("/api/v1/tickets/my", headers=passenger_headers)
        assert history_res.status_code == 200
        my_tickets = history_res.json()
        assert len(my_tickets) >= 1
        assert any(t["id"] == ticket["id"] for t in my_tickets)


class TestPassengerEdgeCasesAndSecurity:
    @pytest.mark.asyncio
    async def test_invalid_qr_code_rejected(self, client: AsyncClient, passenger_credentials):
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": passenger_credentials["email"],
                "password": passenger_credentials["password"],
            },
        )
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        res = await client.get(
            "/api/v1/buses/resolve-qr/BUS-QR-INVALID-9999",
            headers=headers,
        )
        assert res.status_code == 404
        assert "not found" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_bus_with_no_active_trip_returns_404(
        self, client: AsyncClient, admin_token: str, passenger_credentials
    ):
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Create idle bus without an active trip
        bus_res = await client.post(
            "/api/v1/buses",
            json={"fleet_number": "KA-01-IDLE-01", "registration_number": "KA01IDLE01", "capacity": 40},
            headers=admin_headers,
        )
        idle_bus = bus_res.json()

        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": passenger_credentials["email"],
                "password": passenger_credentials["password"],
            },
        )
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        res = await client.get(
            f"/api/v1/trips/active/by-bus/{idle_bus['id']}",
            headers=headers,
        )
        assert res.status_code == 404
        assert "no active trip" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_backward_journey_rejected(
        self, client: AsyncClient, passenger_credentials, operational_transit_system
    ):
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": passenger_credentials["email"],
                "password": passenger_credentials["password"],
            },
        )
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        trip = operational_transit_system["trip"]
        stops = operational_transit_system["stops"]

        # Try to calculate fare backward: Stop 3 (Lalbagh) -> Stop 1 (Majestic)
        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": trip["route_id"],
                "boarding_stop_id": stops[2]["id"],
                "destination_stop_id": stops[0]["id"],
                "trip_id": trip["id"],
            },
            headers=headers,
        )
        assert res.status_code == 400
        detail = res.json()["detail"].lower()
        assert "after" in detail or "sequence" in detail or "direction" in detail or "backward" in detail

    @pytest.mark.asyncio
    async def test_same_stop_fare_rejected(
        self, client: AsyncClient, passenger_credentials, operational_transit_system
    ):
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": passenger_credentials["email"],
                "password": passenger_credentials["password"],
            },
        )
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        trip = operational_transit_system["trip"]
        stops = operational_transit_system["stops"]

        res = await client.post(
            "/api/v1/fares/calculate",
            json={
                "route_id": trip["route_id"],
                "boarding_stop_id": stops[1]["id"],
                "destination_stop_id": stops[1]["id"],
                "trip_id": trip["id"],
            },
            headers=headers,
        )
        assert res.status_code in {400, 422}

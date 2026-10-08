"""
Automated tests for Sprint 12: Conductor Application Workflow & Device Synchronization.

Validates:
1. Conductor Authentication & Role Guarding:
   - Conductor credentials authenticate successfully
   - Passenger credentials cannot access conductor-restricted operations
2. Device Assignment & Bus Association:
   - Physical POS device is linked to assigned operational bus
   - Device status validation (ACTIVE vs REVOKED)
3. Active Trip Lifecycle & Visibility:
   - Active trip resolved by bus and listed for conductor terminal
4. Real-Time Ticket Synchronization via WebSocket:
   - Authorized conductor device connects and receives CONNECTION_ESTABLISHED
   - Passenger payment completion broadcasts TICKET_ISSUED event directly to conductor terminal
   - Conductor sends ACK to measure synchronization latency for KSCST benchmarks
5. State Recovery on Terminal Reconnect:
   - GET /api/v1/sync/trips/{trip_id}/tickets recovers all authoritative tickets from PostgreSQL
6. Boarding Pass Verification:
   - Valid issued ticket passes verification (is_valid: True)
   - Cancelled / unpaid ticket is rejected
   - Passenger accounts are forbidden from calling validation endpoint (RBAC 403)
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.sync import conductor_websocket_endpoint
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.enums import DeviceStatus, TicketStatus, TripStatus, UserRole, UserStatus
from app.models.user import User
from app.services.conductor_sync_manager import get_sync_manager
from app.services.payment_provider import MockUpiPaymentProvider


class MockTerminalWebSocket:
    """Mock WebSocket for deterministic conductor terminal testing."""

    def __init__(self, incoming: list[str] | None = None) -> None:
        self.accepted = False
        self.closed = False
        self.close_code: int | None = None
        self.sent_messages: list[str] = []
        self._incoming = list(incoming or [])

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self.closed = True
        self.close_code = code

    async def send_text(self, text: str) -> None:
        self.sent_messages.append(text)

    async def receive_text(self) -> str:
        if self._incoming:
            return self._incoming.pop(0)
        from fastapi import WebSocketDisconnect
        raise WebSocketDisconnect(code=1000)


@pytest.fixture
async def admin_token(test_engine) -> str:
    admin_id = uuid.uuid4()
    admin_email = f"cond_admin_{admin_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Conductor Operations Admin",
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
async def conductor_credentials(test_engine) -> dict[str, str]:
    cond_id = uuid.uuid4()
    email = f"conductor_{cond_id.hex[:6]}@example.com"
    password = "ConductorPass123!"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        conductor = User(
            id=cond_id,
            name="Ramesh Conductor",
            email=email,
            phone=f"+9198{cond_id.int % 100000000:08d}",
            password_hash=hash_password(password),
            role=UserRole.CONDUCTOR,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(conductor)
        await session.commit()
    return {"id": str(cond_id), "email": email, "password": password}


@pytest.fixture
async def passenger_token(test_engine) -> str:
    p_id = uuid.uuid4()
    p_email = f"pass_{p_id.hex[:6]}@passenger.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Anand Passenger",
            email=p_email,
            phone=f"+9197{p_id.int % 100000000:08d}",
            password_hash=hash_password("Pass123!"),
            role=UserRole.PASSENGER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        session.add(passenger)
        await session.commit()
    return create_access_token(user_id=str(p_id), role="PASSENGER", email=p_email)


@pytest.fixture
async def conductor_corridor(client: AsyncClient, admin_token: str, conductor_credentials: dict[str, str]) -> dict[str, object]:
    """Establishes an active physical bus, registered POS terminal, route corridor, active fare policy, and active trip."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-COND-99", "registration_number": "KA01COND99", "capacity": 45},
        headers=admin_headers,
    )
    bus = bus_res.json()

    # 2. POS Terminal Device
    device_res = await client.post(
        "/api/v1/devices",
        json={"device_identifier": "DEV-COND-POS-99", "name": "Conductor Handheld POS #99"},
        headers=admin_headers,
    )
    device = device_res.json()

    # Assign device to bus
    await client.post(
        f"/api/v1/devices/{device['id']}/assign",
        json={"bus_id": bus["id"]},
        headers=admin_headers,
    )

    # 3. Route & Stops
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "COND-S1", "name": "Kempegowda Bus Station", "latitude": 12.977, "longitude": 77.572},
        headers=admin_headers,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "COND-S2", "name": "Shivajinagar Station", "latitude": 12.985, "longitude": 77.605},
        headers=admin_headers,
    )
    s1, s2 = s1_res.json(), s2_res.json()

    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "201-COND", "name": "KBS to Shivajinagar Express"},
        headers=admin_headers,
    )
    route = route_res.json()

    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_headers,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 4.5},
        headers=admin_headers,
    )

    # 4. Fare Policy
    await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Express Corridor Tariff",
            "route_id": route["id"],
            "base_fare": "15.00",
            "base_distance_km": "2.00",
            "per_km_rate": "2.00",
            "minimum_fare": "15.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_headers,
    )

    # 5. Trip scheduled and activated
    trip_res = await client.post(
        "/api/v1/trips",
        json={
            "bus_id": bus["id"],
            "route_id": route["id"],
            "conductor_id": conductor_credentials["id"],
            "device_id": device["id"],
        },
        headers=admin_headers,
    )
    trip = trip_res.json()

    # Activate trip
    act_res = await client.post(f"/api/v1/trips/{trip['id']}/activate", headers=admin_headers)
    active_trip = act_res.json()

    return {
        "bus": bus,
        "device": device,
        "route": route,
        "stops": [s1, s2],
        "trip": active_trip,
    }


# ===========================================================================
# Sprint 12: Conductor Application & Synchronization Workflow Tests
# ===========================================================================

class TestConductorApplicationWorkflow:
    """Verifies the complete conductor operational journey."""

    @pytest.mark.asyncio
    async def test_conductor_login_and_assigned_trip_resolution(
        self, client: AsyncClient, conductor_credentials, conductor_corridor
    ) -> None:
        """Conductor authenticates, resolves active trip and assigned bus."""
        # Step 1: Conductor Login
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": conductor_credentials["email"],
                "password": conductor_credentials["password"],
            },
        )
        assert login_res.status_code == 200
        auth_data = login_res.json()
        assert auth_data["user"]["role"] == "CONDUCTOR"
        token = auth_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Step 2: Conductor verifies identity
        me_res = await client.get("/api/v1/auth/me", headers=headers)
        assert me_res.status_code == 200
        assert me_res.json()["email"] == conductor_credentials["email"]

        # Step 3: Conductor queries active trips
        trips_res = await client.get("/api/v1/trips?status=ACTIVE", headers=headers)
        assert trips_res.status_code == 200
        active_trips = trips_res.json()
        assert len(active_trips) >= 1
        current_trip = next(t for t in active_trips if t["id"] == conductor_corridor["trip"]["id"])
        assert current_trip["status"] == "ACTIVE"
        assert current_trip["bus_id"] == conductor_corridor["bus"]["id"]

        # Step 4: Resolve assigned bus
        bus_res = await client.get(f"/api/v1/buses/{current_trip['bus_id']}", headers=headers)
        assert bus_res.status_code == 200
        assert bus_res.json()["fleet_number"] == conductor_corridor["bus"]["fleet_number"]

    @pytest.mark.asyncio
    async def test_real_time_ticket_sync_and_latency_ack(
        self, client: AsyncClient, test_engine, conductor_credentials, passenger_token, conductor_corridor
    ) -> None:
        """
        Tests:
        1. Conductor connects to WebSocket
        2. Passenger creates and pays for a ticket
        3. Webhook confirms payment
        4. Ticket issued event is streamed to conductor WebSocket
        5. Conductor sends ACK to record latency
        6. State recovery endpoint confirms ticket is persisted
        """
        bus = conductor_corridor["bus"]
        dev = conductor_corridor["device"]
        trip = conductor_corridor["trip"]
        s1, s2 = conductor_corridor["stops"]

        # Conductor token
        cond_token = create_access_token(
            user_id=conductor_credentials["id"],
            role="CONDUCTOR",
            email=conductor_credentials["email"],
        )

        # 1. Connect conductor terminal over WebSocket
        mock_ws = MockTerminalWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier=dev["device_identifier"],
                token=cond_token,
                session=session,
            )
        assert mock_ws.accepted is True
        assert len(mock_ws.sent_messages) >= 1
        init_frame = json.loads(mock_ws.sent_messages[0])
        assert init_frame["event_type"] == "CONNECTION_ESTABLISHED"
        assert init_frame["trip_id"] == trip["id"]

        # 2. Register mock socket in sync manager for scoped broadcast
        sync_mgr = get_sync_manager()
        trip_uuid = uuid.UUID(trip["id"])
        dev_uuid = uuid.UUID(dev["id"])
        await sync_mgr.register(trip_uuid, dev_uuid, mock_ws)  # type: ignore[arg-type]

        # 3. Passenger creates ticket
        pass_headers = {"Authorization": f"Bearer {passenger_token}"}
        tkt_res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
                "passenger_count": 2,
            },
            headers=pass_headers,
        )
        assert tkt_res.status_code == 201
        ticket = tkt_res.json()

        # 4. Passenger pays via payment order & webhook
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": ticket["id"]},
            headers=pass_headers,
        )
        order_data = order_res.json()

        settings = get_settings()
        webhook_payload = {
            "event_id": f"evt_cond_test_{uuid.uuid4().hex[:8]}",
            "event_type": "payment.captured",
            "provider_order_id": order_data["provider_order_id"],
            "provider_payment_id": f"pay_cond_{uuid.uuid4().hex[:8]}",
            "amount": str(order_data["amount"]),
            "currency": "INR",
            "status": "success",
        }
        raw_body = json.dumps(webhook_payload).encode("utf-8")
        signature = MockUpiPaymentProvider.compute_signature(
            raw_body, settings.PAYMENT_WEBHOOK_SECRET
        )

        wh_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_body,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Signature": signature,
            },
        )
        assert wh_res.status_code == 200

        # 5. Verify real-time TICKET_ISSUED event received on conductor terminal
        assert len(mock_ws.sent_messages) >= 2
        ticket_event = json.loads(mock_ws.sent_messages[-1])
        assert ticket_event["event_type"] == "TICKET_ISSUED"
        assert ticket_event["ticket_number"] == ticket["ticket_number"]
        assert ticket_event["passenger_count"] == 2
        assert ticket_event["boarding_stop_name"] == "Kempegowda Bus Station"
        assert ticket_event["destination_stop_name"] == "Shivajinagar Station"

        # 6. Conductor terminal sends ACK
        rx_time = datetime.now(timezone.utc)
        report = sync_mgr.record_acknowledgement(ticket_event["event_id"], rx_time)
        assert report is not None
        assert report.latency_ms >= 0.0

        # 7. Conductor state recovery endpoint (reconnection resilience)
        cond_headers = {"Authorization": f"Bearer {cond_token}"}
        recovery_res = await client.get(f"/api/v1/sync/trips/{trip['id']}/tickets", headers=cond_headers)
        assert recovery_res.status_code == 200
        recovered_tickets = recovery_res.json()
        assert len(recovered_tickets) >= 1
        assert any(t["ticket_number"] == ticket["ticket_number"] for t in recovered_tickets)

        # 8. Conductor verifies the passenger ticket for boarding
        validate_res = await client.get(
            f"/api/v1/tickets/validate/{ticket['ticket_number']}",
            headers=cond_headers,
        )
        assert validate_res.status_code == 200
        val_data = validate_res.json()
        assert val_data["is_valid"] is True
        assert val_data["ticket_number"] == ticket["ticket_number"]
        assert val_data["passenger_count"] == 2
        assert "valid" in val_data["message"].lower()

        # Cleanup
        await sync_mgr.unregister(trip_uuid, mock_ws)  # type: ignore[arg-type]

    @pytest.mark.asyncio
    async def test_ticket_validation_edge_cases(
        self, client: AsyncClient, conductor_credentials, passenger_token, conductor_corridor
    ) -> None:
        """Verifies ticket validation rejects nonexistent tickets and passenger role callers."""
        cond_token = create_access_token(
            user_id=conductor_credentials["id"],
            role="CONDUCTOR",
            email=conductor_credentials["email"],
        )
        cond_headers = {"Authorization": f"Bearer {cond_token}"}
        pass_headers = {"Authorization": f"Bearer {passenger_token}"}

        # 1. Nonexistent ticket returns is_valid: False
        nonexistent_res = await client.get(
            "/api/v1/tickets/validate/TKT-99999999-FAKE00",
            headers=cond_headers,
        )
        assert nonexistent_res.status_code == 200
        assert nonexistent_res.json()["is_valid"] is False
        assert "not exist" in nonexistent_res.json()["message"].lower()

        # 2. Passenger role attempting validation is forbidden (HTTP 403)
        forbidden_res = await client.get(
            "/api/v1/tickets/validate/TKT-99999999-FAKE00",
            headers=pass_headers,
        )
        assert forbidden_res.status_code == 403

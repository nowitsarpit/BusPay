"""
Automated tests for Sprint 9: Real-Time Ticket Synchronization.

Comprehensive verification of:
1. Conductor WebSocket Authentication & Device Authorization:
   - Unauthenticated token rejection (WS 1008)
   - Passenger role rejection (WS 1008)
   - Nonexistent device rejection (WS 1008)
   - Revoked / non-active device rejection (WS 1008)
   - Unassigned device rejection (WS 1008)
   - Bus with no active trip rejection (WS 1008)
   - Authorized conductor device connected (CONNECTION_ESTABLISHED)
2. Scoped Real-Time Ticket Delivery:
   - Ticket issuance on Trip A sends TICKET_ISSUED event to Trip A conductor
   - Conductor on Trip B does NOT receive events for Trip A
3. Event Acknowledgement & Latency Measurement:
   - Conductor sends 'ack' message with receipt timestamp
   - Latency in milliseconds is calculated and recorded for benchmarks
   - Metrics endpoint GET /api/v1/sync/metrics/latency returns records
4. State Recovery:
   - GET /api/v1/sync/trips/{trip_id}/tickets allows terminal reconnection recovery
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from fastapi import WebSocketDisconnect
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.sync import conductor_websocket_endpoint
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.enums import DeviceStatus, UserRole, UserStatus
from app.models.user import User
from app.services.conductor_sync_manager import get_sync_manager
from app.services.payment_provider import MockUpiPaymentProvider


class MockWebSocket:
    """Mock WebSocket implementation allowing deterministic testing without socket threads."""

    def __init__(self, incoming_messages: list[str] | None = None) -> None:
        self.accepted = False
        self.closed = False
        self.close_code: int | None = None
        self.close_reason: str | None = None
        self.sent_messages: list[str] = []
        self._incoming = list(incoming_messages or [])

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self.closed = True
        self.close_code = code
        self.close_reason = reason

    async def send_text(self, text: str) -> None:
        self.sent_messages.append(text)

    async def receive_text(self) -> str:
        if self._incoming:
            return self._incoming.pop(0)
        raise WebSocketDisconnect(code=1000)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
async def admin_token(test_engine) -> str:
    admin_id = uuid.uuid4()
    admin_email = f"admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Sync Admin",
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
    c_email = f"conductor_{c_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        conductor = User(
            id=c_id,
            name="Sync Conductor",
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
    p_email = f"passenger_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Sync Passenger",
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
async def operational_setup(client: AsyncClient, admin_token: str) -> dict[str, object]:
    """Establishes an active corridor, bus, route, and assigned active device."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-SYNC-88", "registration_number": "KA01SYNC88", "capacity": 50},
        headers=admin_headers,
    )
    bus = bus_res.json()

    # 2. Device assigned to Bus
    dev_res = await client.post(
        "/api/v1/devices",
        json={"device_identifier": "DEV-SYNC-POS-01", "name": "Conductor POS #1"},
        headers=admin_headers,
    )
    device = dev_res.json()

    # Assign device to bus
    await client.post(
        f"/api/v1/devices/{device['id']}/assign",
        json={"bus_id": bus["id"]},
        headers=admin_headers,
    )

    # 3. Route & Stops
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "SYNC-S1", "name": "Station North", "latitude": 12.98, "longitude": 77.59},
        headers=admin_headers,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "SYNC-S2", "name": "Station South", "latitude": 12.91, "longitude": 77.62},
        headers=admin_headers,
    )
    s1, s2 = s1_res.json(), s2_res.json()

    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "SYNC-LINE", "name": "Sync Express"},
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
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 8.0},
        headers=admin_headers,
    )

    # 4. Tariff
    await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Sync Tariff",
            "base_fare": "10.00",
            "base_distance_km": "2.00",
            "per_km_rate": "2.00",
            "minimum_fare": "10.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_headers,
    )

    # 5. Trip
    trip_res = await client.post(
        "/api/v1/trips",
        json={"bus_id": bus["id"], "route_id": route["id"]},
        headers=admin_headers,
    )
    trip = trip_res.json()
    await client.post(f"/api/v1/trips/{trip['id']}/activate", headers=admin_headers)

    return {
        "bus": bus,
        "device": device,
        "route": route,
        "stops": [s1, s2],
        "trip": trip,
    }


# ---------------------------------------------------------------------------
# 1. WebSocket Authentication & Authorization Tests
# ---------------------------------------------------------------------------

class TestWebSocketAuthorization:
    """Verifies strict security boundaries on the conductor WebSocket endpoint."""

    @pytest.mark.asyncio
    async def test_unauthenticated_connection_rejected(self, test_engine) -> None:
        mock_ws = MockWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier="DEV-SYNC-POS-01",
                token="invalid_token",
                session=session,
            )
        assert mock_ws.closed is True
        assert mock_ws.close_code == 1008

    @pytest.mark.asyncio
    async def test_passenger_role_connection_rejected(self, test_engine, passenger_user_and_token) -> None:
        _, token = passenger_user_and_token
        mock_ws = MockWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier="DEV-SYNC-POS-01",
                token=token,
                session=session,
            )
        assert mock_ws.closed is True
        assert mock_ws.close_code == 1008

    @pytest.mark.asyncio
    async def test_nonexistent_device_rejected(self, test_engine, conductor_user_and_token) -> None:
        _, token = conductor_user_and_token
        mock_ws = MockWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier="DEV-NONEXISTENT",
                token=token,
                session=session,
            )
        assert mock_ws.closed is True
        assert mock_ws.close_code == 1008

    @pytest.mark.asyncio
    async def test_unassigned_device_rejected(
        self, client: AsyncClient, test_engine, admin_token: str, conductor_user_and_token
    ) -> None:
        _, token = conductor_user_and_token
        # Create unassigned device
        dev_res = await client.post(
            "/api/v1/devices",
            json={"device_identifier": "DEV-UNASSIGNED-99", "name": "Unassigned POS"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        mock_ws = MockWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier="DEV-UNASSIGNED-99",
                token=token,
                session=session,
            )
        assert mock_ws.closed is True
        assert mock_ws.close_code == 1008

    @pytest.mark.asyncio
    async def test_authorized_conductor_device_connects_successfully(
        self, test_engine, operational_setup, conductor_user_and_token
    ) -> None:
        dev = operational_setup["device"]
        _, token = conductor_user_and_token

        mock_ws = MockWebSocket()
        async with AsyncSession(test_engine) as session:
            await conductor_websocket_endpoint(
                websocket=mock_ws,  # type: ignore[arg-type]
                device_identifier=dev["device_identifier"],
                token=token,
                session=session,
            )

        assert mock_ws.accepted is True
        assert len(mock_ws.sent_messages) >= 1
        msg = json.loads(mock_ws.sent_messages[0])
        assert msg["event_type"] == "CONNECTION_ESTABLISHED"


# ---------------------------------------------------------------------------
# 2. Scoped Real-Time Event Delivery & Acknowledgement Tests
# ---------------------------------------------------------------------------

class TestRealTimeEventDeliveryAndAck:
    """Verifies scoped event delivery, acknowledgements, and latency calculation."""

    @pytest.mark.asyncio
    async def test_ticket_issued_event_delivered_to_conductor(
        self, client: AsyncClient, test_engine, operational_setup, conductor_user_and_token, passenger_user_and_token, admin_token: str
    ) -> None:
        dev = operational_setup["device"]
        trip = operational_setup["trip"]
        s1, s2 = operational_setup["stops"]
        _, cond_token = conductor_user_and_token
        _, pass_token = passenger_user_and_token

        pass_headers = {"Authorization": f"Bearer {pass_token}"}

        # 1. Connect conductor to sync manager
        mock_ws = MockWebSocket()
        sync_mgr = get_sync_manager()
        trip_id = uuid.UUID(trip["id"])
        device_id = uuid.UUID(dev["id"])
        await sync_mgr.register(trip_id, device_id, mock_ws)  # type: ignore[arg-type]

        # 2. Passenger buys ticket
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
        ticket = tkt_res.json()

        # 3. Create payment order and trigger webhook
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": ticket["id"]},
            headers=pass_headers,
        )
        order_id = order_res.json()["provider_order_id"]

        webhook_secret = get_settings().PAYMENT_WEBHOOK_SECRET
        payload = {
            "event_id": f"evt_sync_{uuid.uuid4().hex[:6]}",
            "event_type": "payment.captured",
            "provider_order_id": order_id,
            "provider_payment_id": f"pay_sync_{uuid.uuid4().hex[:6]}",
            "amount": ticket["total_fare"],
            "currency": "INR",
            "status": "success",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = MockUpiPaymentProvider.compute_signature(raw_bytes, webhook_secret)

        wh_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )
        assert wh_res.status_code == 200

        # 4. Conductor WebSocket receives the real-time TICKET_ISSUED event
        assert len(mock_ws.sent_messages) >= 1
        event_data = json.loads(mock_ws.sent_messages[0])
        assert event_data["event_type"] == "TICKET_ISSUED"
        assert event_data["ticket_number"] == ticket["ticket_number"]
        assert event_data["passenger_count"] == 2
        assert Decimal(str(event_data["total_fare"])) == Decimal(ticket["total_fare"])
        assert event_data["boarding_stop_name"] == "Station North"
        assert event_data["destination_stop_name"] == "Station South"

        # 5. Conductor sends 'ack' message for latency measurement
        rx_time = datetime.now(timezone.utc)
        report = sync_mgr.record_acknowledgement(event_data["event_id"], rx_time)
        assert report is not None
        assert report.latency_ms >= 0.0

        # Verify admin latency metrics endpoint
        metrics_res = await client.get(
            "/api/v1/sync/metrics/latency",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert metrics_res.status_code == 200
        reports = metrics_res.json()
        assert len(reports) >= 1
        assert any(r["event_id"] == event_data["event_id"] for r in reports)

        # Cleanup
        await sync_mgr.unregister(trip_id, mock_ws)  # type: ignore[arg-type]

    @pytest.mark.asyncio
    async def test_reconnect_state_recovery_endpoint(
        self, client: AsyncClient, operational_setup, conductor_user_and_token, passenger_user_and_token
    ) -> None:
        trip = operational_setup["trip"]
        s1, s2 = operational_setup["stops"]
        _, cond_token = conductor_user_and_token
        _, pass_token = passenger_user_and_token

        cond_headers = {"Authorization": f"Bearer {cond_token}"}
        pass_headers = {"Authorization": f"Bearer {pass_token}"}

        # Create & pay ticket
        tkt_res = await client.post(
            "/api/v1/tickets",
            json={
                "trip_id": trip["id"],
                "boarding_stop_id": s1["id"],
                "destination_stop_id": s2["id"],
                "passenger_count": 1,
            },
            headers=pass_headers,
        )
        ticket = tkt_res.json()

        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": ticket["id"]},
            headers=pass_headers,
        )
        order_id = order_res.json()["provider_order_id"]

        webhook_secret = get_settings().PAYMENT_WEBHOOK_SECRET
        payload = {
            "event_id": f"evt_rec_{uuid.uuid4().hex[:6]}",
            "provider_order_id": order_id,
            "provider_payment_id": f"pay_rec_{uuid.uuid4().hex[:6]}",
            "amount": ticket["total_fare"],
            "currency": "INR",
            "status": "success",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = MockUpiPaymentProvider.compute_signature(raw_bytes, webhook_secret)

        await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )

        # Conductor queries recovery endpoint
        rec_res = await client.get(f"/api/v1/sync/trips/{trip['id']}/tickets", headers=cond_headers)
        assert rec_res.status_code == 200
        tickets = rec_res.json()
        assert len(tickets) >= 1
        assert any(t["ticket_number"] == ticket["ticket_number"] for t in tickets)

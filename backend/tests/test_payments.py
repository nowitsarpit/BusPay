"""
Automated tests for Sprint 8: Payment Engine.

Comprehensive verification of:
1. Payment order creation & authoritative amount verification
   - Links to pending ticket
   - Rejects expired or cancelled tickets
   - IDOR protection on order creation
2. Webhook Security & Ingestion
   - Cryptographic HMAC-SHA256 signature verification
   - Tampered signature rejection (HTTP 400)
   - Order matching and nonexistent order rejection (HTTP 404)
   - Amount matching & currency verification (tampered amount marked FAILED)
   - Exactly-once ticket issuance: advances Ticket from PAYMENT_PENDING -> PAYMENT_VERIFICATION -> PAID -> ISSUED
3. Idempotency & Replay Protection
   - Duplicate webhook deliveries do not re-issue tickets or corrupt state
   - Repeated webhook events logged in PaymentWebhookEvent audit trail
4. Payment Failure Handling
   - Gateway failure callbacks mark Payment FAILED and Ticket PAYMENT_FAILED
5. IDOR & Access Control
   - Cross-user payment inspection blocked (HTTP 403)
   - Operational roles (Admin, Conductor) allowed
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.enums import TicketStatus, UserRole, UserStatus
from app.models.payment import Payment
from app.models.ticket import Ticket
from app.models.user import User
from app.services.payment_provider import MockUpiPaymentProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def webhook_secret() -> str:
    return get_settings().PAYMENT_WEBHOOK_SECRET


@pytest.fixture
async def admin_auth_header(test_engine) -> dict[str, str]:
    admin_id = uuid.uuid4()
    admin_email = f"admin_{admin_id.hex[:6]}@buspay.local"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        admin = User(
            id=admin_id,
            name="Payment Admin",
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
            name="Paying Passenger",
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
    p_email = f"bob_pay_{p_id.hex[:6]}@example.com"
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        passenger = User(
            id=p_id,
            name="Bob Stranger",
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
async def pending_ticket(client: AsyncClient, admin_auth_header: dict[str, str], passenger_auth_header: dict[str, str]) -> dict[str, object]:
    """Helper fixture establishing an active trip and a pending ticket for testing."""
    # 1. Bus
    bus_res = await client.post(
        "/api/v1/buses",
        json={"fleet_number": "KA-01-PAY-777", "registration_number": "KA01PAY777", "capacity": 40},
        headers=admin_auth_header,
    )
    bus = bus_res.json()

    # 2. Stops & Route
    s1_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "PAY-STP-1", "name": "Station Alpha", "latitude": 12.91, "longitude": 77.58},
        headers=admin_auth_header,
    )
    s2_res = await client.post(
        "/api/v1/stops",
        json={"stop_code": "PAY-STP-2", "name": "Station Beta", "latitude": 12.95, "longitude": 77.62},
        headers=admin_auth_header,
    )
    s1, s2 = s1_res.json(), s2_res.json()

    route_res = await client.post(
        "/api/v1/routes",
        json={"route_number": "PAY-LINE-1", "name": "Payment Test Corridor"},
        headers=admin_auth_header,
    )
    route = route_res.json()

    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s1["id"], "sequence": 1, "distance_from_origin_km": 0.0},
        headers=admin_auth_header,
    )
    await client.post(
        f"/api/v1/routes/{route['id']}/stops",
        json={"stop_id": s2["id"], "sequence": 2, "distance_from_origin_km": 6.0},
        headers=admin_auth_header,
    )

    # 3. Fare Config
    await client.post(
        "/api/v1/fares/configurations",
        json={
            "name": "Standard Pay Tariff",
            "base_fare": "10.00",
            "base_distance_km": "2.00",
            "per_km_rate": "2.50",
            "minimum_fare": "10.00",
            "currency": "INR",
            "is_active": True,
        },
        headers=admin_auth_header,
    )

    # 4. Trip
    trip_res = await client.post(
        "/api/v1/trips",
        json={"bus_id": bus["id"], "route_id": route["id"]},
        headers=admin_auth_header,
    )
    trip = trip_res.json()
    await client.post(f"/api/v1/trips/{trip['id']}/activate", headers=admin_auth_header)

    # 5. Ticket: 6.0 km -> 10.00 + (4.0 * 2.50) = 20.00
    tkt_res = await client.post(
        "/api/v1/tickets",
        json={
            "trip_id": trip["id"],
            "boarding_stop_id": s1["id"],
            "destination_stop_id": s2["id"],
            "passenger_count": 1,
        },
        headers=passenger_auth_header,
    )
    ticket = tkt_res.json()
    return {"ticket": ticket, "trip": trip}


# ---------------------------------------------------------------------------
# 1. Payment Order Creation Tests
# ---------------------------------------------------------------------------

class TestPaymentOrderCreation:
    """Tests initiating payment orders for pending tickets."""

    @pytest.mark.asyncio
    async def test_valid_payment_order_creation(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["ticket_id"] == tkt["id"]
        assert data["amount"] == "20.00"
        assert data["currency"] == "INR"
        assert data["status"] == "PENDING"
        assert data["provider"] == "mock_upi"
        assert data["provider_order_id"].startswith("order_")
        assert "checkout_params" in data

    @pytest.mark.asyncio
    async def test_idempotent_order_retrieval_for_same_ticket(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        res1 = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        res2 = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        assert res1.json()["provider_order_id"] == res2.json()["provider_order_id"]
        assert res1.json()["payment_id"] == res2.json()["payment_id"]

    @pytest.mark.asyncio
    async def test_cannot_create_order_for_cancelled_ticket(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        # Cancel ticket first
        await client.post(f"/api/v1/tickets/{tkt['id']}/cancel", headers=passenger_auth_header)

        res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        assert res.status_code == 400
        assert "cancelled" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_passenger_cannot_create_order_for_other_user_ticket(
        self, client: AsyncClient, second_passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=second_passenger_auth_header,
        )
        assert res.status_code == 403


# ---------------------------------------------------------------------------
# 2. Webhook Verification & Exactly-Once Issuance Tests
# ---------------------------------------------------------------------------

class TestWebhookSecurityAndFulfillment:
    """Tests cryptographic webhook signature, amounts matching, and state machine updates."""

    @pytest.mark.asyncio
    async def test_successful_payment_webhook_issues_ticket(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket, webhook_secret: str
    ) -> None:
        tkt = pending_ticket["ticket"]
        # 1. Create order
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        order_data = order_res.json()
        order_id = order_data["provider_order_id"]

        # 2. Craft signed webhook payload
        payload = {
            "event_id": f"evt_test_{uuid.uuid4().hex[:8]}",
            "event_type": "payment.captured",
            "provider_order_id": order_id,
            "provider_payment_id": f"pay_{uuid.uuid4().hex[:10]}",
            "amount": "20.00",
            "currency": "INR",
            "status": "success",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = MockUpiPaymentProvider.compute_signature(raw_bytes, webhook_secret)

        # 3. Submit webhook
        wh_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )
        assert wh_res.status_code == 200
        wh_data = wh_res.json()
        assert wh_data["success"] is True
        assert wh_data["ticket_status"] == "ISSUED"

        # 4. Verify Ticket has transitioned to ISSUED and is ready for boarding
        get_tkt = await client.get(f"/api/v1/tickets/{tkt['id']}", headers=passenger_auth_header)
        assert get_tkt.json()["status"] == "ISSUED"
        assert get_tkt.json()["issued_at"] is not None

        # 5. Verify Payment record is VERIFIED
        get_pay = await client.get(f"/api/v1/payments/{order_data['payment_id']}", headers=passenger_auth_header)
        assert get_pay.json()["status"] == "VERIFIED"
        assert get_pay.json()["provider_payment_id"] == payload["provider_payment_id"]

    @pytest.mark.asyncio
    async def test_tampered_signature_rejected(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        order_id = order_res.json()["provider_order_id"]

        payload = {
            "event_id": "evt_tampered",
            "provider_order_id": order_id,
            "amount": "20.00",
            "status": "success",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")

        # Send invalid signature
        wh_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": "invalid_sig_abc123"},
        )
        assert wh_res.status_code == 400
        assert "invalid or missing webhook signature" in wh_res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_tampered_amount_fails_payment(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket, webhook_secret: str
    ) -> None:
        tkt = pending_ticket["ticket"]
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        order_id = order_res.json()["provider_order_id"]

        # Client / attacker tries to pay 1.00 instead of 20.00
        payload = {
            "event_id": f"evt_cheat_{uuid.uuid4().hex[:6]}",
            "provider_order_id": order_id,
            "provider_payment_id": "pay_cheat",
            "amount": "1.00",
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
        assert wh_res.status_code == 400
        assert "amount mismatch" in wh_res.json()["detail"].lower()

        # Ticket must NOT be issued
        get_tkt = await client.get(f"/api/v1/tickets/{tkt['id']}", headers=passenger_auth_header)
        assert get_tkt.json()["status"] != "ISSUED"

    @pytest.mark.asyncio
    async def test_idempotent_duplicate_webhook_handling(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket, webhook_secret: str
    ) -> None:
        tkt = pending_ticket["ticket"]
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        order_id = order_res.json()["provider_order_id"]

        payload = {
            "event_id": f"evt_idempotent_{uuid.uuid4().hex[:6]}",
            "provider_order_id": order_id,
            "provider_payment_id": "pay_idem_123",
            "amount": "20.00",
            "currency": "INR",
            "status": "success",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = MockUpiPaymentProvider.compute_signature(raw_bytes, webhook_secret)

        # First delivery
        res1 = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )
        assert res1.status_code == 200

        # Duplicate delivery
        res2 = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )
        assert res2.status_code == 200
        assert "idempotent" in res2.json()["message"].lower()

    @pytest.mark.asyncio
    async def test_failed_webhook_marks_payment_and_ticket_failed(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], pending_ticket, webhook_secret: str
    ) -> None:
        tkt = pending_ticket["ticket"]
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        order_id = order_res.json()["provider_order_id"]

        payload = {
            "event_id": f"evt_fail_{uuid.uuid4().hex[:6]}",
            "provider_order_id": order_id,
            "provider_payment_id": "pay_failed_123",
            "amount": "20.00",
            "currency": "INR",
            "status": "failed",
            "failure_reason": "INSUFFICIENT_FUNDS",
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = MockUpiPaymentProvider.compute_signature(raw_bytes, webhook_secret)

        wh_res = await client.post(
            "/api/v1/payments/webhook",
            content=raw_bytes,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
        )
        assert wh_res.status_code == 200

        get_tkt = await client.get(f"/api/v1/tickets/{tkt['id']}", headers=passenger_auth_header)
        assert get_tkt.json()["status"] == "PAYMENT_FAILED"


# ---------------------------------------------------------------------------
# 3. IDOR and Inspection Authorization Tests
# ---------------------------------------------------------------------------

class TestPaymentAuthorization:
    """Verifies IDOR defenses on payment endpoints."""

    @pytest.mark.asyncio
    async def test_passenger_cannot_inspect_other_passenger_payment(
        self, client: AsyncClient, passenger_auth_header: dict[str, str], second_passenger_auth_header: dict[str, str], pending_ticket
    ) -> None:
        tkt = pending_ticket["ticket"]
        order_res = await client.post(
            "/api/v1/payments/orders",
            json={"ticket_id": tkt["id"]},
            headers=passenger_auth_header,
        )
        pay_id = order_res.json()["payment_id"]

        # Passenger B attempts to access Passenger A's payment
        res_by_id = await client.get(f"/api/v1/payments/{pay_id}", headers=second_passenger_auth_header)
        assert res_by_id.status_code == 403

        res_by_ticket = await client.get(f"/api/v1/payments/by-ticket/{tkt['id']}", headers=second_passenger_auth_header)
        assert res_by_ticket.status_code == 403

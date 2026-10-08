"""
Payment Engine Service.

DOMAIN RESPONSIBILITIES:
- Secure digital payment order orchestration.
- Integration with Sprint 7 Ticket lifecycle:
  NEVER trust frontend for payment completion.
  Ticket transitions to PAID and ISSUED strictly through verified webhook processing.
- Multi-layer Webhook Verification:
  1. Cryptographic HMAC signature verification
  2. Order ID existence and matching
  3. Authoritative amount check (received == expected)
  4. Currency check (received == expected)
  5. Idempotency & replay defense (PaymentWebhookEvent audit table)
  6. Atomic database transactional consistency
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import PaymentStatus, TicketStatus, UserRole
from app.models.payment import Payment, PaymentWebhookEvent
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.models.user import User
from app.schemas.payment import (
    PaymentOrderCreateRequest,
    PaymentOrderResponse,
    WebhookProcessingResponse,
)
from app.services.conductor_sync_manager import get_sync_manager
from app.services.payment_provider import PaymentProvider, get_payment_provider


class PaymentService:
    """Service orchestrating payments, provider interactions, and webhook verification."""

    def __init__(
        self,
        session: AsyncSession,
        provider: PaymentProvider | None = None,
    ) -> None:
        self.session = session
        self.provider = provider or get_payment_provider()

    # -------------------------------------------------------------------------
    # Payment Order Creation
    # -------------------------------------------------------------------------

    async def create_payment_order(
        self,
        user: User,
        request: PaymentOrderCreateRequest,
    ) -> PaymentOrderResponse:
        """
        Create a payment order for an unpaid ticket in PAYMENT_PENDING status.
        Never accepts client-submitted pricing.
        """
        now = datetime.now(timezone.utc)

        # 1. Fetch and validate Ticket
        ticket = await self.session.get(Ticket, request.ticket_id)
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket '{request.ticket_id}' not found.",
            )

        # 2. Authorization / IDOR guard
        if user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN}:
            if ticket.passenger_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to pay for this ticket.",
                )

        # 3. State verification
        if ticket.status in {TicketStatus.PAID, TicketStatus.ISSUED, TicketStatus.BOARDED, TicketStatus.COMPLETED}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ticket is already '{ticket.status.value}'.",
            )
        if ticket.status == TicketStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ticket has been cancelled.",
            )

        # 4. Expiration check
        expires_at = ticket.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if now >= expires_at:
            ticket.status = TicketStatus.EXPIRED
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ticket expired at {expires_at.isoformat()} and cannot be paid.",
            )

        # 5. Check if an existing PENDING payment already exists for this ticket
        existing_query = select(Payment).where(
            Payment.ticket_id == ticket.id,
            Payment.status == PaymentStatus.PENDING,
        )
        existing_res = await self.session.execute(existing_query)
        existing_payment = existing_res.scalar_one_or_none()

        if existing_payment:
            return PaymentOrderResponse(
                payment_id=existing_payment.id,
                ticket_id=ticket.id,
                amount=existing_payment.amount,
                currency=existing_payment.currency,
                status=existing_payment.status,
                provider=existing_payment.provider,
                provider_order_id=existing_payment.provider_order_id,
                checkout_params={
                    "provider": existing_payment.provider,
                    "order_id": existing_payment.provider_order_id,
                    "amount": str(existing_payment.amount),
                    "currency": existing_payment.currency,
                    "receipt_id": ticket.ticket_number,
                },
                created_at=existing_payment.created_at,
            )

        # 6. Call Payment Provider to create external order
        order_result = self.provider.create_order(
            amount=ticket.total_fare,
            currency=ticket.currency,
            receipt_id=ticket.ticket_number,
        )

        # 7. Persist internal Payment entity
        payment = Payment(
            ticket_id=ticket.id,
            passenger_id=ticket.passenger_id,
            amount=ticket.total_fare,
            currency=ticket.currency,
            status=PaymentStatus.PENDING,
            provider=order_result.provider,
            provider_order_id=order_result.provider_order_id,
            created_at=now,
        )
        self.session.add(payment)
        await self.session.commit()
        await self.session.refresh(payment)

        return PaymentOrderResponse(
            payment_id=payment.id,
            ticket_id=ticket.id,
            amount=payment.amount,
            currency=payment.currency,
            status=payment.status,
            provider=payment.provider,
            provider_order_id=payment.provider_order_id,
            checkout_params=order_result.checkout_params,
            created_at=payment.created_at,
        )

    # -------------------------------------------------------------------------
    # Inbound Webhook Processing (Cryptographic & Transactional Verification)
    # -------------------------------------------------------------------------

    async def process_webhook(
        self,
        raw_payload: bytes,
        signature_header: str | None,
    ) -> WebhookProcessingResponse:
        """
        Verify and process inbound payment gateway webhook.
        Ensures cryptographic integrity, amount matching, and exactly-once ticket issuance.
        """
        now = datetime.now(timezone.utc)

        # 1. Cryptographic signature check
        if not signature_header or not self.provider.verify_webhook_signature(raw_payload, signature_header):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or missing webhook signature.",
            )

        # 2. Parse event payload
        try:
            event = self.provider.parse_webhook_event(raw_payload)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Malformed webhook payload: {str(exc)}",
            )

        # 3. Idempotency check: has this event ID already been processed?
        event_check_query = select(PaymentWebhookEvent).where(PaymentWebhookEvent.event_id == event.event_id)
        event_check_res = await self.session.execute(event_check_query)
        existing_event = event_check_res.scalar_one_or_none()
        if existing_event:
            return WebhookProcessingResponse(
                success=True,
                message="Webhook event already processed (idempotent).",
                payment_id=existing_event.payment_id,
                event_id=event.event_id,
            )

        # 4. Locate internal Payment record by provider_order_id
        payment_query = select(Payment).where(Payment.provider_order_id == event.provider_order_id)
        payment_res = await self.session.execute(payment_query)
        payment = payment_res.scalar_one_or_none()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Payment for order '{event.provider_order_id}' not found.",
            )

        # 5. Idempotency check: is payment already verified?
        if payment.status == PaymentStatus.VERIFIED:
            # Audit the duplicate event
            audit_event = PaymentWebhookEvent(
                payment_id=payment.id,
                event_id=event.event_id,
                provider=payment.provider,
                event_type=event.event_type,
                payload_json=raw_payload.decode("utf-8"),
                signature=signature_header,
                is_processed=True,
                processed_at=now,
            )
            self.session.add(audit_event)
            await self.session.commit()
            return WebhookProcessingResponse(
                success=True,
                message="Payment already verified (idempotent duplicate event).",
                payment_id=payment.id,
                event_id=event.event_id,
                ticket_status=TicketStatus.ISSUED.value,
            )

        # 6. Verify Amount and Currency against internal authoritative values
        if event.amount != payment.amount:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = f"Amount mismatch: received {event.amount}, expected {payment.amount}."
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment amount mismatch: received {event.amount}, expected {payment.amount}.",
            )

        if event.currency != payment.currency:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = f"Currency mismatch: received {event.currency}, expected {payment.currency}."
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment currency mismatch: received {event.currency}, expected {payment.currency}.",
            )

        # 7. Fetch Ticket and verify state
        ticket = await self.session.get(Ticket, payment.ticket_id)
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket '{payment.ticket_id}' not found.",
            )

        if ticket.status in {TicketStatus.EXPIRED, TicketStatus.CANCELLED}:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = f"Cannot process payment for ticket in '{ticket.status.value}' status."
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ticket is in terminal state '{ticket.status.value}'.",
            )

        # 8. Apply Transactional Transition
        if event.status == "success":
            payment.status = PaymentStatus.VERIFIED
            payment.provider_payment_id = event.provider_payment_id
            payment.verified_at = now

            # Progress Ticket through controlled state transitions:
            # PAYMENT_PENDING -> PAYMENT_VERIFICATION -> PAID -> ISSUED
            ticket.transition_to(TicketStatus.PAYMENT_VERIFICATION, now=now)
            ticket.transition_to(TicketStatus.PAID, now=now)
            ticket.transition_to(TicketStatus.ISSUED, now=now)
        else:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = event.failure_reason or "Payment failed at gateway."
            ticket.transition_to(TicketStatus.PAYMENT_VERIFICATION, now=now)
            ticket.transition_to(TicketStatus.PAYMENT_FAILED, now=now)

        # 9. Record Webhook Audit Log
        audit_event = PaymentWebhookEvent(
            payment_id=payment.id,
            event_id=event.event_id,
            provider=payment.provider,
            event_type=event.event_type,
            payload_json=raw_payload.decode("utf-8"),
            signature=signature_header,
            is_processed=True,
            processed_at=now,
        )
        self.session.add(audit_event)

        # 10. Commit atomically
        await self.session.commit()
        await self.session.refresh(payment)
        await self.session.refresh(ticket)

        # 11. Real-time Conductor WebSocket Sync if ticket is issued
        if ticket.status == TicketStatus.ISSUED:
            try:
                trip = await self.session.get(Trip, ticket.trip_id)
                bus_id = trip.bus_id if trip else ticket.trip_id
                sync_mgr = get_sync_manager()
                await sync_mgr.broadcast_ticket_event(
                    trip_id=ticket.trip_id,
                    bus_id=bus_id,
                    ticket=ticket,
                    transaction_reference=payment.provider_payment_id,
                )
            except Exception:
                pass

        return WebhookProcessingResponse(
            success=True,
            message=f"Payment {payment.status.value} and ticket updated to {ticket.status.value}.",
            payment_id=payment.id,
            event_id=event.event_id,
            ticket_status=ticket.status.value,
        )

    # -------------------------------------------------------------------------
    # Payment Retrieval & Lookup
    # -------------------------------------------------------------------------

    async def get_payment_by_id(self, payment_id: uuid.UUID) -> Payment | None:
        """Fetch payment by ID."""
        return await self.session.get(Payment, payment_id)

    async def get_payment_by_ticket(self, ticket_id: uuid.UUID) -> Payment | None:
        """Fetch payment for a specific ticket."""
        query = select(Payment).where(Payment.ticket_id == ticket_id).order_by(Payment.created_at.desc())
        res = await self.session.execute(query)
        return res.scalar_one_or_none()

    async def list_payments(
        self,
        status_filter: PaymentStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Payment]:
        """List payments with pagination and status filter."""
        query = select(Payment).order_by(Payment.created_at.desc()).offset(offset).limit(limit)
        if status_filter is not None:
            query = query.where(Payment.status == status_filter)
        res = await self.session.execute(query)
        return res.scalars().all()

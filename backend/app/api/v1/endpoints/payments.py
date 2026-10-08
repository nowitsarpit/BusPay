"""
Payment Engine API endpoints.

SECURITY & INTEGRITY:
- Orders:
  Authenticated passenger initiates digital payment order for pending ticket.
- Webhook:
  Provider callback endpoint with strict cryptographic signature verification.
  Processes raw payload bytes to prevent any encoding distortion.
  Ensures idempotent, exactly-once ticket issuance.
- Lookup:
  IDOR guarded: Users can only inspect their own payment records.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Sequence

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import PaymentStatus, UserRole
from app.models.user import User
from app.schemas.payment import (
    PaymentOrderCreateRequest,
    PaymentOrderResponse,
    PaymentResponse,
    WebhookProcessingResponse,
)
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get(
    "",
    response_model=list[PaymentResponse],
    summary="List payments (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def list_payments(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: PaymentStatus | None = Query(None, alias="status", description="Filter by payment status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[PaymentResponse]:
    """Retrieve operational payments with pagination and status filters."""
    service = PaymentService(session)
    return await service.list_payments(status_filter=status_filter, offset=offset, limit=limit)


@router.post(
    "/orders",
    response_model=PaymentOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a digital payment order for a pending ticket",
)
async def create_payment_order(
    request: PaymentOrderCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PaymentOrderResponse:
    """Initiate a payment order with external payment provider."""
    service = PaymentService(session)
    return await service.create_payment_order(current_user, request)


@router.post(
    "/webhook",
    response_model=WebhookProcessingResponse,
    summary="Inbound payment provider webhook callback",
)
async def process_payment_webhook(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    x_webhook_signature: str | None = Header(None, alias="X-Webhook-Signature"),
) -> WebhookProcessingResponse:
    """
    Process incoming payment provider webhook.
    Cryptographically verifies signature against raw payload bytes.
    Authoritatively issues ticket if payment is verified.
    """
    raw_body = await request.body()
    service = PaymentService(session)
    return await service.process_webhook(raw_body, x_webhook_signature)


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    summary="Get payment details by ID (IDOR protected)",
)
async def get_payment_by_id(
    payment_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PaymentResponse:
    """Retrieve details of a payment transaction."""
    service = PaymentService(session)
    payment = await service.get_payment_by_id(payment_id)
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found.",
        )

    # IDOR Check
    if current_user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR}:
        if payment.passenger_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this payment.",
            )

    return payment


@router.get(
    "/by-ticket/{ticket_id}",
    response_model=PaymentResponse,
    summary="Get payment by associated ticket ID (IDOR protected)",
)
async def get_payment_by_ticket(
    ticket_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PaymentResponse:
    """Retrieve payment associated with a given ticket."""
    service = PaymentService(session)
    payment = await service.get_payment_by_ticket(ticket_id)
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment for ticket not found.",
        )

    # IDOR Check
    if current_user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR}:
        if payment.passenger_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this payment.",
            )

    return payment

"""
Payment Engine Pydantic schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PaymentStatus


class PaymentOrderCreateRequest(BaseModel):
    """Payload to initiate a digital payment order for a pending ticket."""

    ticket_id: uuid.UUID = Field(..., description="Target ticket awaiting payment")


class PaymentOrderResponse(BaseModel):
    """Order parameters returned to frontend to initiate checkout."""

    model_config = ConfigDict(from_attributes=True)

    payment_id: uuid.UUID
    ticket_id: uuid.UUID
    amount: Decimal
    currency: str
    status: PaymentStatus
    provider: str
    provider_order_id: str
    checkout_params: dict[str, Any]
    created_at: datetime


class PaymentResponse(BaseModel):
    """Authoritative payment details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    passenger_id: uuid.UUID
    amount: Decimal
    currency: str
    status: PaymentStatus
    provider: str
    provider_order_id: str
    provider_payment_id: str | None
    failure_reason: str | None
    verified_at: datetime | None
    created_at: datetime


class WebhookProcessingResponse(BaseModel):
    """Response returned upon processing inbound payment gateway webhook."""

    success: bool
    message: str
    payment_id: uuid.UUID | None = None
    event_id: str
    ticket_status: str | None = None

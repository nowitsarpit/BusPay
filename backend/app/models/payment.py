"""
Payment Engine ORM models.

DOMAIN INVARIANTS:
- Payment != Ticket.
  A Payment record tracks a monetary transaction processed through an external payment gateway.
- Provider Abstraction:
  Decouples the Ticket model from any particular payment provider's payload structure.
- Idempotency & Webhook Auditing:
  PaymentWebhookEvent records every webhook delivery with signature, raw payload, and event ID
  to guarantee exactly-once processing and replay defense.
- Authoritative Amounts:
  Amounts are typed strictly as Numeric(10, 2) in database and Decimal in Python.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import PaymentStatus


class Payment(Base):
    """
    Authoritative internal payment transaction entity.
    Maintains provider references, state transitions, and audit timestamps.
    """

    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tickets.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Associated ticket being purchased",
    )
    passenger_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Purchasing user ID",
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Authoritative monetary amount payable",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        comment="ISO 4217 currency code",
    )
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False),
        nullable=False,
        default=PaymentStatus.CREATED,
        index=True,
        comment="Internal payment lifecycle status",
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Identifier of the payment gateway (e.g. mock_upi, razorpay)",
    )
    provider_order_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        comment="Gateway-side order reference",
    )
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        index=True,
        comment="Gateway-side transaction/payment reference",
    )
    failure_reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Reason code or message if payment failed",
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when payment was cryptographically verified",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    ticket = relationship("Ticket", lazy="selectin")
    passenger = relationship("User", lazy="selectin")
    webhook_events: Mapped[list["PaymentWebhookEvent"]] = relationship(
        "PaymentWebhookEvent",
        back_populates="payment",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint("amount >= 0", name="chk_payments_amount_non_negative"),
        Index("ix_payments_ticket_status", "ticket_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<Payment id={self.id} ticket={self.ticket_id} "
            f"status={self.status.value} amount={self.amount} {self.currency}>"
        )


class PaymentWebhookEvent(Base):
    """
    Audit log of received payment gateway webhooks for idempotency and replay protection.
    """

    __tablename__ = "payment_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        comment="Unique identifier of the webhook event from provider",
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Webhook event type (e.g. payment.captured, payment.failed)",
    )
    payload_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Raw payload JSON text for auditable verification",
    )
    signature: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Inbound cryptographic signature",
    )
    is_processed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    payment: Mapped["Payment"] = relationship("Payment", back_populates="webhook_events")

    def __repr__(self) -> str:
        return f"<PaymentWebhookEvent id={self.id} event_id={self.event_id} type={self.event_type}>"

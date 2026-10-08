"""
Ticketing Engine ORM models and State Machine.

DOMAIN INVARIANTS:
- Ticket != Fare != Trip.
  A Ticket represents a passenger travel transaction bound to a specific operational Trip.
- State Machine:
  CREATED -> PAYMENT_PENDING -> PAYMENT_VERIFICATION -> PAID -> ISSUED -> BOARDED -> COMPLETED
  Terminal / Failure: PAYMENT_FAILED, EXPIRED, CANCELLED.
  No arbitrary client modifications or transition bypassing is allowed.
- Multi-Passenger:
  A single Ticket transaction can cover multiple passengers (passenger_count >= 1).
  TicketPassenger models individual passenger sequences within that transaction.
- Historical Immutability & Auditing:
  Snapshot fields capture route number, stop names, distance, unit fare, and total fare
  at time of ticketing, preserving auditability if routes/stops/fares change in the future.
- Authoritative Pricing & Money Handling:
  Fares are typed strictly as Numeric(10, 2) in database and Decimal in Python.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TicketStatus


class InvalidTicketStateTransitionError(Exception):
    """Raised when an illegal lifecycle state transition is attempted on a Ticket."""

    def __init__(self, current_status: TicketStatus, target_status: TicketStatus, reason: str | None = None) -> None:
        message = f"Cannot transition ticket from '{current_status.value}' to '{target_status.value}'."
        if reason:
            message += f" Reason: {reason}"
        super().__init__(message)
        self.current_status = current_status
        self.target_status = target_status


# Authoritative Allowed Transitions Graph
ALLOWED_TICKET_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.CREATED: {TicketStatus.PAYMENT_PENDING, TicketStatus.CANCELLED},
    TicketStatus.PAYMENT_PENDING: {
        TicketStatus.PAYMENT_VERIFICATION,
        TicketStatus.EXPIRED,
        TicketStatus.CANCELLED,
    },
    TicketStatus.PAYMENT_VERIFICATION: {
        TicketStatus.PAID,
        TicketStatus.PAYMENT_FAILED,
    },
    TicketStatus.PAID: {
        TicketStatus.ISSUED,
    },
    TicketStatus.ISSUED: {
        TicketStatus.BOARDED,
        TicketStatus.CANCELLED,
    },
    TicketStatus.BOARDED: {
        TicketStatus.COMPLETED,
    },
    TicketStatus.COMPLETED: set(),  # Terminal
    TicketStatus.PAYMENT_FAILED: set(),  # Terminal
    TicketStatus.EXPIRED: set(),  # Terminal
    TicketStatus.CANCELLED: set(),  # Terminal
}


def generate_ticket_reference() -> str:
    """Generate a unique, human-readable public ticket reference (e.g. TKT-20261008-A1B2C3)."""
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y%m%d")
    random_hex = secrets.token_hex(4).upper()
    return f"TKT-{date_str}-{random_hex}"


class Ticket(Base):
    """
    Authoritative transit ticket entity.
    Maintains journey context, immutable historical snapshot, and lifecycle timestamps.
    """

    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    ticket_number: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        default=generate_ticket_reference,
        comment="Public, unique, human-readable ticket reference code",
    )
    passenger_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Account ID of the purchasing passenger",
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("trips.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Operational trip on which this ticket is valid",
    )
    route_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("routes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Route of travel",
    )
    boarding_stop_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("stops.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Origin / boarding physical stop",
    )
    destination_stop_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("stops.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Destination / alighting physical stop",
    )
    passenger_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Number of passengers traveling on this ticket transaction",
    )

    # -------------------------------------------------------------------------
    # Immutable Historical Audit Snapshots
    # -------------------------------------------------------------------------
    route_number_snapshot: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Route number at the time ticket was issued",
    )
    boarding_stop_name_snapshot: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Boarding stop name at the time ticket was issued",
    )
    destination_stop_name_snapshot: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Destination stop name at the time ticket was issued",
    )
    distance_km_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Canonical journey distance in km snapshot",
    )
    unit_fare: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Authoritative single-passenger fare calculated by backend",
    )
    total_fare: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Authoritative total payable amount (unit_fare * passenger_count)",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        comment="ISO 4217 currency code",
    )
    fare_config_id_snapshot: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        nullable=True,
        comment="Fare configuration policy active at time of calculation",
    )

    # -------------------------------------------------------------------------
    # Lifecycle & Timestamps
    # -------------------------------------------------------------------------
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, native_enum=False),
        nullable=False,
        default=TicketStatus.CREATED,
        index=True,
        comment="Controlled operational ticket status",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Expiration timestamp for unpaid ticket",
    )
    issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when payment was verified and ticket was officially issued",
    )
    boarded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when passenger boarded the bus",
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when journey was completed",
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp if ticket was cancelled prior to boarding",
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

    # -------------------------------------------------------------------------
    # Relationships
    # -------------------------------------------------------------------------
    passenger = relationship("User", lazy="selectin")
    trip = relationship("Trip", lazy="selectin")
    route = relationship("Route", lazy="selectin")
    boarding_stop = relationship("Stop", foreign_keys=[boarding_stop_id], lazy="selectin")
    destination_stop = relationship("Stop", foreign_keys=[destination_stop_id], lazy="selectin")
    passengers: Mapped[list["TicketPassenger"]] = relationship(
        "TicketPassenger",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketPassenger.passenger_sequence",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint("passenger_count >= 1", name="chk_tickets_passenger_count_positive"),
        CheckConstraint("unit_fare >= 0", name="chk_tickets_unit_fare_non_negative"),
        CheckConstraint("total_fare >= 0", name="chk_tickets_total_fare_non_negative"),
        CheckConstraint("distance_km_snapshot >= 0", name="chk_tickets_distance_non_negative"),
        Index("ix_tickets_passenger_status", "passenger_id", "status"),
        Index("ix_tickets_trip_status", "trip_id", "status"),
    )

    # -------------------------------------------------------------------------
    # Domain State Machine Methods
    # -------------------------------------------------------------------------
    def can_transition_to(self, target_status: TicketStatus) -> bool:
        """Check if transitioning to target_status is valid from current status."""
        return target_status in ALLOWED_TICKET_TRANSITIONS.get(self.status, set())

    def transition_to(self, target_status: TicketStatus, now: datetime | None = None) -> None:
        """
        Transition ticket to target_status while enforcing valid state graph
        and updating corresponding lifecycle timestamps.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        # Check expiration if currently in an unpaid state
        if self.status in {TicketStatus.CREATED, TicketStatus.PAYMENT_PENDING}:
            expires_at = self.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if now >= expires_at and target_status != TicketStatus.EXPIRED:
                raise InvalidTicketStateTransitionError(
                    self.status,
                    target_status,
                    reason=f"Ticket expired at {expires_at.isoformat()}.",
                )

        if not self.can_transition_to(target_status):
            raise InvalidTicketStateTransitionError(self.status, target_status)

        self.status = target_status

        # Update lifecycle timestamps deterministically
        if target_status == TicketStatus.ISSUED and self.issued_at is None:
            self.issued_at = now
        elif target_status == TicketStatus.BOARDED and self.boarded_at is None:
            self.boarded_at = now
        elif target_status == TicketStatus.COMPLETED and self.completed_at is None:
            self.completed_at = now
        elif target_status == TicketStatus.CANCELLED and self.cancelled_at is None:
            self.cancelled_at = now

    def __repr__(self) -> str:
        return (
            f"<Ticket id={self.id} ref={self.ticket_number} "
            f"status={self.status.value} total={self.total_fare} {self.currency}>"
        )


class TicketPassenger(Base):
    """
    Individual passenger entity within a multi-passenger ticket.
    Enables discrete sequence tracking (1..N) without unnecessary PII collection.
    """

    __tablename__ = "ticket_passengers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    passenger_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="1-indexed sequence order within the ticket group (1, 2, ..., N)",
    )
    name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Optional passenger name or label (e.g. 'Passenger 1', 'John Doe')",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="passengers")

    __table_args__ = (
        UniqueConstraint("ticket_id", "passenger_sequence", name="uq_ticket_passenger_sequence"),
        CheckConstraint("passenger_sequence >= 1", name="chk_ticket_passenger_seq_positive"),
    )

    def __repr__(self) -> str:
        return f"<TicketPassenger ticket={self.ticket_id} seq={self.passenger_sequence}>"

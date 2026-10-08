"""
Bus and BusQRCode ORM models.

DOMAIN INVARIANTS:
- QR != Route != Trip.
- The QR code identifies the physical bus.
- A bus may operate different routes and different trips over time.
- The QR code must NOT permanently encode a route or trip.
- Fleet number and registration number (license plate) must be globally unique.
- Operational status is controlled by BusStatus enum.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import BusStatus


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    fleet_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Operator-defined fleet identifier (e.g. BUS-101)",
    )
    registration_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Government registration/license plate number",
    )
    status: Mapped[BusStatus] = mapped_column(
        Enum(BusStatus, native_enum=False),
        nullable=False,
        default=BusStatus.ACTIVE,
        index=True,
    )
    capacity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=40,
    )
    model: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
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
    qr_code: Mapped["BusQRCode | None"] = relationship(
        "BusQRCode",
        back_populates="bus",
        uselist=False,
        cascade="all, delete-orphan",
    )
    devices: Mapped[list["Device"]] = relationship(
        "Device",
        back_populates="assigned_bus",
    )

    def __repr__(self) -> str:
        return f"<Bus id={self.id} fleet={self.fleet_number} status={self.status}>"


class BusQRCode(Base):
    __tablename__ = "bus_qr_codes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    bus_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("buses.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
        comment="Physical bus associated with this static QR code",
    )
    code: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: f"BPQ-{secrets.token_urlsafe(24)}",
        comment="Secure cryptographically random, immutable QR identity token",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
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
    bus: Mapped["Bus"] = relationship(
        "Bus",
        back_populates="qr_code",
    )

    def __repr__(self) -> str:
        return f"<BusQRCode id={self.id} bus_id={self.bus_id} active={self.is_active}>"

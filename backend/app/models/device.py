"""
Device ORM model.

DOMAIN INVARIANTS:
- A conductor-side device must be represented separately from the bus.
- Bus != Device.
- A bus can have a registered operational device, but the device has its own
  independent identity, lifecycle, assignment, and revocation state.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import DeviceStatus


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    device_identifier: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        comment="Hardware identifier or cryptographic device fingerprint",
    )
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Human-readable device name or label (e.g. Conductor POS Alpha)",
    )
    model: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Device hardware model or specifications",
    )
    status: Mapped[DeviceStatus] = mapped_column(
        Enum(DeviceStatus, native_enum=False),
        nullable=False,
        default=DeviceStatus.PENDING,
        index=True,
    )
    assigned_bus_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("buses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Currently assigned bus (nullable)",
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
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
    assigned_bus: Mapped["Bus | None"] = relationship(
        "Bus",
        back_populates="devices",
    )

    def __repr__(self) -> str:
        return f"<Device id={self.id} identifier={self.device_identifier} status={self.status}>"

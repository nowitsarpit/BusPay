"""
Trip ORM model.

DOMAIN INVARIANTS:
- A Trip represents an operational instance of a bus running a route:
    Bus + Route + Conductor + Device = Trip
- Bus != Route != Trip.
- A bus may operate different routes over different trips.
- Lifecycle:
    SCHEDULED ──> ACTIVE ──> COMPLETED
        │           │
        └──> CANCELLED <──┘
- A physical bus can have at most one ACTIVE trip at any given time.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TripStatus


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    bus_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("buses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Physical bus operating this trip",
    )
    route_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("routes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Transit route being traversed",
    )
    conductor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Assigned conductor operating this trip",
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("devices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Assigned conductor mobile terminal / POS device",
    )
    status: Mapped[TripStatus] = mapped_column(
        Enum(TripStatus, native_enum=False),
        nullable=False,
        default=TripStatus.SCHEDULED,
        index=True,
    )
    scheduled_start_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Planned departure time",
    )
    actual_start_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when trip was transitioned to ACTIVE",
    )
    actual_end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when trip reached COMPLETED or CANCELLED",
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
    bus: Mapped["Bus"] = relationship("Bus")  # noqa: F821
    route: Mapped["Route"] = relationship("Route")  # noqa: F821
    conductor: Mapped["User | None"] = relationship("User")  # noqa: F821
    device: Mapped["Device | None"] = relationship("Device")  # noqa: F821

    __table_args__ = (
        Index("ix_trips_bus_status", "bus_id", "status"),
        Index("ix_trips_route_status", "route_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Trip id={self.id} bus={self.bus_id} route={self.route_id} status={self.status}>"

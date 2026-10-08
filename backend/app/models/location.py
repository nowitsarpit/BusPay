"""
Bus Location and Telemetry ORM models.

DOMAIN INVARIANTS:
- BusLocationUpdate:
    Immutable historical audit log of every valid GPS ping received from authorized devices.
    Contains timestamp, geographic coordinates, speed, heading, and accuracy.
    Linked to bus, device, and active trip (if active at time of telemetry).
- BusLatestLocation:
    High-performance, single-row-per-bus projection of the most recent valid GPS reading.
    Optimized for low-latency dispatch and route-matching queries without scanning historical logs.
- Geospatial Constraints:
    Latitude must be in [-90.0, 90.0].
    Longitude must be in [-180.0, 180.0].
    Speed (if present) must be non-negative.
    Heading (if present) must be within [0.0, 360.0].
    Accuracy (if present) must be non-negative.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class BusLocationUpdate(Base):
    __tablename__ = "bus_location_updates"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    bus_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("buses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Physical bus transmitting telemetry",
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("devices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Hardware device reporting location",
    )
    trip_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("trips.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Active operational trip at the moment of update (nullable)",
    )
    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Geographic latitude in degrees [-90.0, 90.0]",
    )
    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Geographic longitude in degrees [-180.0, 180.0]",
    )
    speed_kmh: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Instantaneous GPS speed in km/h",
    )
    heading_degrees: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Bearing/heading in degrees from true north [0.0, 360.0]",
    )
    accuracy_meters: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Estimated horizontal GPS accuracy radius in meters",
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Hardware GPS capture timestamp",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        comment="Server ingestion timestamp",
    )

    # Relationships
    bus = relationship("Bus", lazy="selectin")
    device = relationship("Device", lazy="selectin")
    trip = relationship("Trip", lazy="selectin")

    __table_args__ = (
        CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name="chk_bus_locations_latitude",
        ),
        CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name="chk_bus_locations_longitude",
        ),
        CheckConstraint(
            "speed_kmh IS NULL OR speed_kmh >= 0.0",
            name="chk_bus_locations_speed",
        ),
        CheckConstraint(
            "heading_degrees IS NULL OR (heading_degrees >= 0.0 AND heading_degrees <= 360.0)",
            name="chk_bus_locations_heading",
        ),
        CheckConstraint(
            "accuracy_meters IS NULL OR accuracy_meters >= 0.0",
            name="chk_bus_locations_accuracy",
        ),
        Index("ix_bus_locations_bus_timestamp", "bus_id", "timestamp"),
        Index("ix_bus_locations_trip_timestamp", "trip_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return (
            f"<BusLocationUpdate id={self.id} bus_id={self.bus_id} "
            f"lat={self.latitude} lon={self.longitude} time={self.timestamp}>"
        )


class BusLatestLocation(Base):
    __tablename__ = "bus_latest_locations"

    bus_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("buses.id", ondelete="CASCADE"),
        primary_key=True,
        comment="Physical bus identifier (PK / 1:1 projection)",
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("devices.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Hardware device reporting location",
    )
    trip_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("trips.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Active operational trip at the moment of update (nullable)",
    )
    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Geographic latitude in degrees [-90.0, 90.0]",
    )
    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Geographic longitude in degrees [-180.0, 180.0]",
    )
    speed_kmh: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Instantaneous GPS speed in km/h",
    )
    heading_degrees: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Bearing/heading in degrees from true north [0.0, 360.0]",
    )
    accuracy_meters: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Estimated horizontal GPS accuracy radius in meters",
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Hardware GPS capture timestamp",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        comment="Server update timestamp",
    )

    # Relationships
    bus = relationship("Bus", lazy="selectin")
    device = relationship("Device", lazy="selectin")
    trip = relationship("Trip", lazy="selectin")

    __table_args__ = (
        CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name="chk_bus_latest_latitude",
        ),
        CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name="chk_bus_latest_longitude",
        ),
        CheckConstraint(
            "speed_kmh IS NULL OR speed_kmh >= 0.0",
            name="chk_bus_latest_speed",
        ),
        CheckConstraint(
            "heading_degrees IS NULL OR (heading_degrees >= 0.0 AND heading_degrees <= 360.0)",
            name="chk_bus_latest_heading",
        ),
        CheckConstraint(
            "accuracy_meters IS NULL OR accuracy_meters >= 0.0",
            name="chk_bus_latest_accuracy",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<BusLatestLocation bus_id={self.bus_id} "
            f"lat={self.latitude} lon={self.longitude} updated={self.updated_at}>"
        )

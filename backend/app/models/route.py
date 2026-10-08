"""
Route, Stop, and RouteStop ORM models.

DOMAIN INVARIANTS:
- Route != Stop != RouteStop.
- RouteStop is an explicit association entity:
    Route ──< RouteStop >── Stop
- Sequence is 1-indexed and strictly unique per route: UNIQUE(route_id, sequence).
- Distance semantics: distance_from_origin_km represents the cumulative distance
  in kilometers from the first stop (origin, sequence=1 where distance=0.0).
  Distance must be non-negative (>= 0.0).
- Geographic coordinates: Latitude [-90.0, 90.0] and Longitude [-180.0, 180.0]
  stored as floating point / numeric representation.
- Referential integrity: ondelete="RESTRICT" prevents accidental destruction of
  historical stop/route linkages.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import RouteStatus, StopStatus


class Stop(Base):
    __tablename__ = "stops"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    stop_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Unique identifier/code for the physical stop (e.g. STP-101)",
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
        comment="Public stop name (e.g. Majestic Bus Station)",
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
    status: Mapped[StopStatus] = mapped_column(
        Enum(StopStatus, native_enum=False),
        nullable=False,
        default=StopStatus.ACTIVE,
        index=True,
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
    route_stops: Mapped[list["RouteStop"]] = relationship(
        "RouteStop",
        back_populates="stop",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name="chk_stops_latitude_range",
        ),
        CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name="chk_stops_longitude_range",
        ),
    )

    def __repr__(self) -> str:
        return f"<Stop id={self.id} code={self.stop_code} name={self.name}>"


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    route_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Public service route number (e.g. 335-E, KIA-8)",
    )
    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Route descriptive title (e.g. Majestic to Electronic City)",
    )
    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    status: Mapped[RouteStatus] = mapped_column(
        Enum(RouteStatus, native_enum=False),
        nullable=False,
        default=RouteStatus.ACTIVE,
        index=True,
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

    # Relationships — ordered by sequence
    route_stops: Mapped[list["RouteStop"]] = relationship(
        "RouteStop",
        back_populates="route",
        order_by="RouteStop.sequence",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Route id={self.id} number={self.route_number} name={self.name}>"


class RouteStop(Base):
    __tablename__ = "route_stops"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    route_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stop_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("stops.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="1-indexed sequence order along the route (1, 2, 3...)",
    )
    distance_from_origin_km: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        comment="Canonical cumulative distance in km from route origin stop (seq 1 = 0.0)",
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
    route: Mapped["Route"] = relationship(
        "Route",
        back_populates="route_stops",
    )
    stop: Mapped["Stop"] = relationship(
        "Stop",
        back_populates="route_stops",
    )

    __table_args__ = (
        UniqueConstraint("route_id", "sequence", name="uq_route_stops_route_sequence"),
        CheckConstraint("sequence >= 1", name="chk_route_stops_sequence_positive"),
        CheckConstraint(
            "distance_from_origin_km >= 0.0",
            name="chk_route_stops_distance_non_negative",
        ),
        Index("ix_route_stops_route_sequence", "route_id", "sequence"),
    )

    def __repr__(self) -> str:
        return (
            f"<RouteStop route={self.route_id} stop={self.stop_id} "
            f"seq={self.sequence} dist={self.distance_from_origin_km}km>"
        )

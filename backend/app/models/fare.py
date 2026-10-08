"""
Fare Engine ORM models.

DOMAIN INVARIANTS:
- Fare != Ticket != Payment.
  A FareConfiguration defines authoritative data-driven pricing rules.
  It does not create or represent a sold ticket or financial payment transaction.
- Monetary Values:
  All monetary attributes (base_fare, per_km_rate, minimum_fare, maximum_fare)
  are represented as Numeric(10, 2) in database and Decimal in Python.
  Binary floating-point numbers are strictly forbidden for currency.
- Scope:
  A FareConfiguration may optionally be scoped to a specific route (route_id),
  or be global/system-wide (route_id IS NULL) when is_active=True.
- Validation:
  Rates, distances, and fares must be non-negative.
  maximum_fare, when defined, must be greater than or equal to minimum_fare.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class FareConfiguration(Base):
    """
    Data-driven fare configuration defining distance tiers, base rates,
    and clamping constraints.
    """

    __tablename__ = "fare_configurations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Human-readable configuration label (e.g. 'Standard Ordinary Stage Tariff 2026')",
    )
    route_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("routes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Optional route-specific override; NULL denotes system-wide default tariff",
    )
    base_fare: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Fixed charge covering travel up to base_distance_km",
    )
    base_distance_km: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Distance threshold in kilometers covered entirely by base_fare",
    )
    per_km_rate: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Incremental rate per kilometer beyond base_distance_km",
    )
    minimum_fare: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Absolute minimum floor payable regardless of discounts or distance",
    )
    maximum_fare: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Optional maximum ceiling payable for any single leg along the route",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        comment="ISO 4217 3-letter currency code (e.g. INR)",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        index=True,
        comment="Whether this configuration is currently active and eligible for calculation",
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

    # Relationship to Route (optional)
    route = relationship("Route", lazy="selectin")

    __table_args__ = (
        CheckConstraint("base_fare >= 0", name="chk_fare_config_base_fare_non_negative"),
        CheckConstraint("base_distance_km >= 0", name="chk_fare_config_base_distance_non_negative"),
        CheckConstraint("per_km_rate >= 0", name="chk_fare_config_per_km_rate_non_negative"),
        CheckConstraint("minimum_fare >= 0", name="chk_fare_config_minimum_fare_non_negative"),
        CheckConstraint(
            "maximum_fare IS NULL OR maximum_fare >= minimum_fare",
            name="chk_fare_config_max_gte_min",
        ),
        Index("ix_fare_config_active_route", "is_active", "route_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<FareConfiguration id={self.id} name='{self.name}' "
            f"base={self.base_fare} min={self.minimum_fare} active={self.is_active}>"
        )

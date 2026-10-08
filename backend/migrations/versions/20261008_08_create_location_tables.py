"""create location tables

Revision ID: 20261008_08
Revises: 20261008_07
Create Date: 2026-10-08 14:00:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_08"
down_revision: Union[str, None] = "20261008_07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. bus_location_updates
    op.create_table(
        "bus_location_updates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bus_id", sa.Uuid(), nullable=False, comment="Physical bus transmitting telemetry"),
        sa.Column("device_id", sa.Uuid(), nullable=False, comment="Hardware device reporting location"),
        sa.Column("trip_id", sa.Uuid(), nullable=True, comment="Active operational trip at telemetry time"),
        sa.Column("latitude", sa.Float(), nullable=False, comment="Geographic latitude [-90, 90]"),
        sa.Column("longitude", sa.Float(), nullable=False, comment="Geographic longitude [-180, 180]"),
        sa.Column("speed_kmh", sa.Float(), nullable=True, comment="Speed in km/h"),
        sa.Column("heading_degrees", sa.Float(), nullable=True, comment="Heading in degrees [0, 360]"),
        sa.Column("accuracy_meters", sa.Float(), nullable=True, comment="Horizontal accuracy radius in meters"),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, comment="Hardware GPS timestamp"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["bus_id"], ["buses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="chk_bus_locations_latitude"),
        sa.CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="chk_bus_locations_longitude"),
        sa.CheckConstraint("speed_kmh IS NULL OR speed_kmh >= 0.0", name="chk_bus_locations_speed"),
        sa.CheckConstraint("heading_degrees IS NULL OR (heading_degrees >= 0.0 AND heading_degrees <= 360.0)", name="chk_bus_locations_heading"),
        sa.CheckConstraint("accuracy_meters IS NULL OR accuracy_meters >= 0.0", name="chk_bus_locations_accuracy"),
    )
    op.create_index("ix_bus_location_updates_bus_id", "bus_location_updates", ["bus_id"])
    op.create_index("ix_bus_location_updates_device_id", "bus_location_updates", ["device_id"])
    op.create_index("ix_bus_location_updates_trip_id", "bus_location_updates", ["trip_id"])
    op.create_index("ix_bus_location_updates_timestamp", "bus_location_updates", ["timestamp"])
    op.create_index("ix_bus_locations_bus_timestamp", "bus_location_updates", ["bus_id", "timestamp"])
    op.create_index("ix_bus_locations_trip_timestamp", "bus_location_updates", ["trip_id", "timestamp"])

    # 2. bus_latest_locations
    op.create_table(
        "bus_latest_locations",
        sa.Column("bus_id", sa.Uuid(), nullable=False, comment="Physical bus identifier"),
        sa.Column("device_id", sa.Uuid(), nullable=False, comment="Hardware device reporting location"),
        sa.Column("trip_id", sa.Uuid(), nullable=True, comment="Active operational trip at telemetry time"),
        sa.Column("latitude", sa.Float(), nullable=False, comment="Geographic latitude [-90, 90]"),
        sa.Column("longitude", sa.Float(), nullable=False, comment="Geographic longitude [-180, 180]"),
        sa.Column("speed_kmh", sa.Float(), nullable=True, comment="Speed in km/h"),
        sa.Column("heading_degrees", sa.Float(), nullable=True, comment="Heading in degrees [0, 360]"),
        sa.Column("accuracy_meters", sa.Float(), nullable=True, comment="Horizontal accuracy radius in meters"),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, comment="Hardware GPS timestamp"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["bus_id"], ["buses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("bus_id"),
        sa.CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="chk_bus_latest_latitude"),
        sa.CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="chk_bus_latest_longitude"),
        sa.CheckConstraint("speed_kmh IS NULL OR speed_kmh >= 0.0", name="chk_bus_latest_speed"),
        sa.CheckConstraint("heading_degrees IS NULL OR (heading_degrees >= 0.0 AND heading_degrees <= 360.0)", name="chk_bus_latest_heading"),
        sa.CheckConstraint("accuracy_meters IS NULL OR accuracy_meters >= 0.0", name="chk_bus_latest_accuracy"),
    )
    op.create_index("ix_bus_latest_locations_trip_id", "bus_latest_locations", ["trip_id"])


def downgrade() -> None:
    op.drop_index("ix_bus_latest_locations_trip_id", table_name="bus_latest_locations")
    op.drop_table("bus_latest_locations")
    op.drop_index("ix_bus_locations_trip_timestamp", table_name="bus_location_updates")
    op.drop_index("ix_bus_locations_bus_timestamp", table_name="bus_location_updates")
    op.drop_index("ix_bus_location_updates_timestamp", table_name="bus_location_updates")
    op.drop_index("ix_bus_location_updates_trip_id", table_name="bus_location_updates")
    op.drop_index("ix_bus_location_updates_device_id", table_name="bus_location_updates")
    op.drop_index("ix_bus_location_updates_bus_id", table_name="bus_location_updates")
    op.drop_table("bus_location_updates")

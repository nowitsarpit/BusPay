"""create route and stop tables

Revision ID: 20261008_03
Revises: 20261008_02
Create Date: 2026-10-08 12:24:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_03"
down_revision: Union[str, None] = "20261008_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create stops table
    op.create_table(
        "stops",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("stop_code", sa.String(length=50), nullable=False, comment="Unique identifier/code for the physical stop (e.g. STP-101)"),
        sa.Column("name", sa.String(length=150), nullable=False, comment="Public stop name (e.g. Majestic Bus Station)"),
        sa.Column("latitude", sa.Float(), nullable=False, comment="Geographic latitude in degrees [-90.0, 90.0]"),
        sa.Column("longitude", sa.Float(), nullable=False, comment="Geographic longitude in degrees [-180.0, 180.0]"),
        sa.Column("status", sa.Enum("ACTIVE", "INACTIVE", name="stop_status_enum", native_enum=False), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="chk_stops_latitude_range"),
        sa.CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="chk_stops_longitude_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stops_stop_code", "stops", ["stop_code"], unique=True)
    op.create_index("ix_stops_name", "stops", ["name"])
    op.create_index("ix_stops_status", "stops", ["status"])

    # 2. Create routes table
    op.create_table(
        "routes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("route_number", sa.String(length=50), nullable=False, comment="Public service route number (e.g. 335-E, KIA-8)"),
        sa.Column("name", sa.String(length=200), nullable=False, comment="Route descriptive title"),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("status", sa.Enum("ACTIVE", "INACTIVE", name="route_status_enum", native_enum=False), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_routes_route_number", "routes", ["route_number"], unique=True)
    op.create_index("ix_routes_status", "routes", ["status"])

    # 3. Create route_stops association table
    op.create_table(
        "route_stops",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("route_id", sa.Uuid(), nullable=False),
        sa.Column("stop_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False, comment="1-indexed sequence order along route"),
        sa.Column("distance_from_origin_km", sa.Float(), nullable=False, server_default="0.0", comment="Cumulative distance in km from route origin"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("sequence >= 1", name="chk_route_stops_sequence_positive"),
        sa.CheckConstraint("distance_from_origin_km >= 0.0", name="chk_route_stops_distance_non_negative"),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stop_id"], ["stops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("route_id", "sequence", name="uq_route_stops_route_sequence"),
    )
    op.create_index("ix_route_stops_route_id", "route_stops", ["route_id"])
    op.create_index("ix_route_stops_stop_id", "route_stops", ["stop_id"])
    op.create_index("ix_route_stops_route_sequence", "route_stops", ["route_id", "sequence"])


def downgrade() -> None:
    op.drop_table("route_stops")
    op.drop_table("routes")
    op.drop_table("stops")

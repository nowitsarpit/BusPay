"""create trips table

Revision ID: 20261008_04
Revises: 20261008_03
Create Date: 2026-10-08 12:29:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_04"
down_revision: Union[str, None] = "20261008_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "trips",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bus_id", sa.Uuid(), nullable=False, comment="Physical bus operating this trip"),
        sa.Column("route_id", sa.Uuid(), nullable=False, comment="Transit route being traversed"),
        sa.Column("conductor_id", sa.Uuid(), nullable=True, comment="Assigned conductor operating this trip"),
        sa.Column("device_id", sa.Uuid(), nullable=True, comment="Assigned conductor mobile terminal / POS device"),
        sa.Column("status", sa.Enum("SCHEDULED", "ACTIVE", "COMPLETED", "CANCELLED", name="trip_status_enum", native_enum=False), nullable=False, server_default="SCHEDULED"),
        sa.Column("scheduled_start_time", sa.DateTime(timezone=True), nullable=True, comment="Planned departure time"),
        sa.Column("actual_start_time", sa.DateTime(timezone=True), nullable=True, comment="Timestamp when trip was transitioned to ACTIVE"),
        sa.Column("actual_end_time", sa.DateTime(timezone=True), nullable=True, comment="Timestamp when trip reached COMPLETED or CANCELLED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["bus_id"], ["buses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["conductor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trips_bus_id", "trips", ["bus_id"])
    op.create_index("ix_trips_route_id", "trips", ["route_id"])
    op.create_index("ix_trips_conductor_id", "trips", ["conductor_id"])
    op.create_index("ix_trips_device_id", "trips", ["device_id"])
    op.create_index("ix_trips_status", "trips", ["status"])
    op.create_index("ix_trips_bus_status", "trips", ["bus_id", "status"])
    op.create_index("ix_trips_route_status", "trips", ["route_id", "status"])


def downgrade() -> None:
    op.drop_table("trips")

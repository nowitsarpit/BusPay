"""create fare tables

Revision ID: 20261008_05
Revises: 20261008_04
Create Date: 2026-10-08 13:15:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_05"
down_revision: Union[str, None] = "20261008_04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fare_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False, comment="Human-readable configuration label"),
        sa.Column("route_id", sa.Uuid(), nullable=True, comment="Optional route-specific override; NULL denotes system-wide default"),
        sa.Column("base_fare", sa.Numeric(precision=10, scale=2), nullable=False, comment="Fixed charge covering travel up to base_distance_km"),
        sa.Column("base_distance_km", sa.Numeric(precision=10, scale=2), nullable=False, comment="Distance threshold in kilometers covered entirely by base_fare"),
        sa.Column("per_km_rate", sa.Numeric(precision=10, scale=2), nullable=False, comment="Incremental rate per kilometer beyond base_distance_km"),
        sa.Column("minimum_fare", sa.Numeric(precision=10, scale=2), nullable=False, comment="Absolute minimum floor payable"),
        sa.Column("maximum_fare", sa.Numeric(precision=10, scale=2), nullable=True, comment="Optional maximum ceiling payable"),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR", comment="ISO 4217 3-letter currency code"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true"), comment="Active status"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("base_fare >= 0", name="chk_fare_config_base_fare_non_negative"),
        sa.CheckConstraint("base_distance_km >= 0", name="chk_fare_config_base_distance_non_negative"),
        sa.CheckConstraint("per_km_rate >= 0", name="chk_fare_config_per_km_rate_non_negative"),
        sa.CheckConstraint("minimum_fare >= 0", name="chk_fare_config_minimum_fare_non_negative"),
        sa.CheckConstraint("maximum_fare IS NULL OR maximum_fare >= minimum_fare", name="chk_fare_config_max_gte_min"),
    )
    op.create_index("ix_fare_configurations_route_id", "fare_configurations", ["route_id"])
    op.create_index("ix_fare_configurations_is_active", "fare_configurations", ["is_active"])
    op.create_index("ix_fare_config_active_route", "fare_configurations", ["is_active", "route_id"])


def downgrade() -> None:
    op.drop_index("ix_fare_config_active_route", table_name="fare_configurations")
    op.drop_index("ix_fare_configurations_is_active", table_name="fare_configurations")
    op.drop_index("ix_fare_configurations_route_id", table_name="fare_configurations")
    op.drop_table("fare_configurations")

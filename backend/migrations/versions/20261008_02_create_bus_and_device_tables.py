"""create bus and device tables

Revision ID: 20261008_02
Revises: 20261008_01
Create Date: 2026-10-08 12:01:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_02"
down_revision: Union[str, None] = "20261008_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create buses table
    op.create_table(
        "buses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fleet_number", sa.String(length=50), nullable=False, comment="Operator fleet identifier (e.g. BUS-101)"),
        sa.Column("registration_number", sa.String(length=50), nullable=False, comment="Government license plate number"),
        sa.Column("status", sa.Enum("ACTIVE", "IN_SERVICE", "MAINTENANCE", "OUT_OF_SERVICE", name="bus_status_enum", native_enum=False), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="40"),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_buses_fleet_number", "buses", ["fleet_number"], unique=True)
    op.create_index("ix_buses_registration_number", "buses", ["registration_number"], unique=True)
    op.create_index("ix_buses_status", "buses", ["status"])

    # 2. Create bus_qr_codes table (QR identifies physical bus)
    op.create_table(
        "bus_qr_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bus_id", sa.Uuid(), nullable=False, comment="Physical bus associated with this static QR code"),
        sa.Column("code", sa.String(length=64), nullable=False, comment="Secure cryptographically random QR token"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["bus_id"], ["buses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bus_qr_codes_bus_id", "bus_qr_codes", ["bus_id"], unique=True)
    op.create_index("ix_bus_qr_codes_code", "bus_qr_codes", ["code"], unique=True)

    # 3. Create devices table (Bus != Device)
    op.create_table(
        "devices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("device_identifier", sa.String(length=100), nullable=False, comment="Hardware fingerprint or unique device ID"),
        sa.Column("name", sa.String(length=100), nullable=False, comment="Device label/name"),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("status", sa.Enum("PENDING", "ACTIVE", "REVOKED", name="device_status_enum", native_enum=False), nullable=False),
        sa.Column("assigned_bus_id", sa.Uuid(), nullable=True, comment="Currently assigned bus (nullable)"),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["assigned_bus_id"], ["buses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_devices_device_identifier", "devices", ["device_identifier"], unique=True)
    op.create_index("ix_devices_status", "devices", ["status"])
    op.create_index("ix_devices_assigned_bus_id", "devices", ["assigned_bus_id"])


def downgrade() -> None:
    op.drop_table("devices")
    op.drop_table("bus_qr_codes")
    op.drop_table("buses")

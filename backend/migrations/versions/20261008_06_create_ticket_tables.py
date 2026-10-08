"""create ticket tables

Revision ID: 20261008_06
Revises: 20261008_05
Create Date: 2026-10-08 13:30:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_06"
down_revision: Union[str, None] = "20261008_05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_number", sa.String(length=64), nullable=False, comment="Public unique ticket reference code"),
        sa.Column("passenger_id", sa.Uuid(), nullable=False, comment="Purchasing user ID"),
        sa.Column("trip_id", sa.Uuid(), nullable=False, comment="Operational trip ID"),
        sa.Column("route_id", sa.Uuid(), nullable=False, comment="Route ID"),
        sa.Column("boarding_stop_id", sa.Uuid(), nullable=False, comment="Origin stop ID"),
        sa.Column("destination_stop_id", sa.Uuid(), nullable=False, comment="Destination stop ID"),
        sa.Column("passenger_count", sa.Integer(), server_default="1", nullable=False, comment="Number of passengers"),
        sa.Column("route_number_snapshot", sa.String(length=50), nullable=False, comment="Route number snapshot"),
        sa.Column("boarding_stop_name_snapshot", sa.String(length=150), nullable=False, comment="Boarding stop name snapshot"),
        sa.Column("destination_stop_name_snapshot", sa.String(length=150), nullable=False, comment="Destination stop name snapshot"),
        sa.Column("distance_km_snapshot", sa.Numeric(precision=10, scale=2), nullable=False, comment="Distance snapshot"),
        sa.Column("unit_fare", sa.Numeric(precision=10, scale=2), nullable=False, comment="Unit fare calculated by backend"),
        sa.Column("total_fare", sa.Numeric(precision=10, scale=2), nullable=False, comment="Total fare payable"),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False, comment="ISO currency"),
        sa.Column("fare_config_id_snapshot", sa.Uuid(), nullable=True, comment="Fare config snapshot"),
        sa.Column("status", sa.Enum("CREATED", "PAYMENT_PENDING", "PAYMENT_VERIFICATION", "PAID", "ISSUED", "BOARDED", "COMPLETED", "PAYMENT_FAILED", "EXPIRED", "CANCELLED", name="ticket_status_enum", native_enum=False), server_default="CREATED", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, comment="Expiration timestamp"),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("boarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["passenger_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["boarding_stop_id"], ["stops.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["destination_stop_id"], ["stops.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_number"),
        sa.CheckConstraint("passenger_count >= 1", name="chk_tickets_passenger_count_positive"),
        sa.CheckConstraint("unit_fare >= 0", name="chk_tickets_unit_fare_non_negative"),
        sa.CheckConstraint("total_fare >= 0", name="chk_tickets_total_fare_non_negative"),
        sa.CheckConstraint("distance_km_snapshot >= 0", name="chk_tickets_distance_non_negative"),
    )
    op.create_index("ix_tickets_ticket_number", "tickets", ["ticket_number"], unique=True)
    op.create_index("ix_tickets_passenger_id", "tickets", ["passenger_id"])
    op.create_index("ix_tickets_trip_id", "tickets", ["trip_id"])
    op.create_index("ix_tickets_status", "tickets", ["status"])
    op.create_index("ix_tickets_expires_at", "tickets", ["expires_at"])
    op.create_index("ix_tickets_passenger_status", "tickets", ["passenger_id", "status"])
    op.create_index("ix_tickets_trip_status", "tickets", ["trip_id", "status"])

    op.create_table(
        "ticket_passengers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("passenger_sequence", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_id", "passenger_sequence", name="uq_ticket_passenger_sequence"),
        sa.CheckConstraint("passenger_sequence >= 1", name="chk_ticket_passenger_seq_positive"),
    )
    op.create_index("ix_ticket_passengers_ticket_id", "ticket_passengers", ["ticket_id"])


def downgrade() -> None:
    op.drop_index("ix_ticket_passengers_ticket_id", table_name="ticket_passengers")
    op.drop_table("ticket_passengers")
    op.drop_index("ix_tickets_trip_status", table_name="tickets")
    op.drop_index("ix_tickets_passenger_status", table_name="tickets")
    op.drop_index("ix_tickets_expires_at", table_name="tickets")
    op.drop_index("ix_tickets_status", table_name="tickets")
    op.drop_index("ix_tickets_trip_id", table_name="tickets")
    op.drop_index("ix_tickets_passenger_id", table_name="tickets")
    op.drop_index("ix_tickets_ticket_number", table_name="tickets")
    op.drop_table("tickets")

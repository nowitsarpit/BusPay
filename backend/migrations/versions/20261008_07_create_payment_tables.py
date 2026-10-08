"""create payment tables

Revision ID: 20261008_07
Revises: 20261008_06
Create Date: 2026-10-08 13:40:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261008_07"
down_revision: Union[str, None] = "20261008_06"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False, comment="Associated ticket being purchased"),
        sa.Column("passenger_id", sa.Uuid(), nullable=False, comment="Purchasing user ID"),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False, comment="Authoritative amount payable"),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False, comment="ISO 4217 code"),
        sa.Column("status", sa.Enum("CREATED", "PENDING", "VERIFIED", "FAILED", "EXPIRED", "REFUNDED", name="payment_status_enum", native_enum=False), server_default="CREATED", nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False, comment="Payment provider name"),
        sa.Column("provider_order_id", sa.String(length=100), nullable=False, comment="External order ID"),
        sa.Column("provider_payment_id", sa.String(length=100), nullable=True, comment="External payment/transaction ID"),
        sa.Column("failure_reason", sa.String(length=255), nullable=True, comment="Failure code/reason"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True, comment="Verification timestamp"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["passenger_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_order_id"),
        sa.UniqueConstraint("provider_payment_id"),
        sa.CheckConstraint("amount >= 0", name="chk_payments_amount_non_negative"),
    )
    op.create_index("ix_payments_ticket_id", "payments", ["ticket_id"])
    op.create_index("ix_payments_passenger_id", "payments", ["passenger_id"])
    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_provider_order_id", "payments", ["provider_order_id"], unique=True)
    op.create_index("ix_payments_provider_payment_id", "payments", ["provider_payment_id"], unique=True)
    op.create_index("ix_payments_ticket_status", "payments", ["ticket_id", "status"])

    op.create_table(
        "payment_webhook_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=True),
        sa.Column("event_id", sa.String(length=100), nullable=False, comment="Unique webhook event ID"),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("signature", sa.String(length=255), nullable=False),
        sa.Column("is_processed", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )
    op.create_index("ix_payment_webhook_events_event_id", "payment_webhook_events", ["event_id"], unique=True)
    op.create_index("ix_payment_webhook_events_payment_id", "payment_webhook_events", ["payment_id"])


def downgrade() -> None:
    op.drop_index("ix_payment_webhook_events_payment_id", table_name="payment_webhook_events")
    op.drop_index("ix_payment_webhook_events_event_id", table_name="payment_webhook_events")
    op.drop_table("payment_webhook_events")
    op.drop_index("ix_payments_ticket_status", table_name="payments")
    op.drop_index("ix_payments_provider_payment_id", table_name="payments")
    op.drop_index("ix_payments_provider_order_id", table_name="payments")
    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_index("ix_payments_passenger_id", table_name="payments")
    op.drop_index("ix_payments_ticket_id", table_name="payments")
    op.drop_table("payments")

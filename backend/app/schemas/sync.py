"""
Real-Time Ticket Synchronization Pydantic schemas.

Strictly filters operational payloads:
- Excludes passwords, tokens, payment secrets, and unnecessary PII.
- Contains only operational transit details needed on the conductor terminal.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class SyncTicketEvent(BaseModel):
    """Authoritative operational ticket event dispatched to conductor devices."""

    model_config = ConfigDict(from_attributes=True)

    event_id: str = Field(..., description="Unique event identifier for idempotency and ordering")
    event_type: str = Field("TICKET_ISSUED", description="Event action type")
    server_sequence: int = Field(..., description="Monotonically increasing sequence number")
    ticket_number: str
    trip_id: uuid.UUID
    bus_id: uuid.UUID
    route_number: str
    boarding_stop_name: str
    destination_stop_name: str
    passenger_count: int
    total_fare: Decimal
    currency: str
    status: str
    transaction_reference: str | None = None
    issued_at: datetime


class SyncAckMessage(BaseModel):
    """Conductor device acknowledgement of event receipt for latency measurement."""

    action: str = Field("ack", description="Action verb")
    event_id: str = Field(..., description="Acknowledged event ID")
    client_received_at: datetime = Field(..., description="Timestamp when client received event")


class SyncLatencyReport(BaseModel):
    """Latency metrics report supporting KSCST performance evaluation."""

    event_id: str
    ticket_number: str
    issued_at: datetime
    client_received_at: datetime
    latency_ms: float

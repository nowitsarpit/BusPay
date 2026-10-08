"""
Ticketing Engine Pydantic schemas.

Enforces zero-trust on client input:
- Clients cannot supply fare, currency, distance, or target ticket status.
- All pricing and journey data is authoritatively derived on the backend.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import TicketStatus


class TicketCreateRequest(BaseModel):
    """Payload for creating a new self-ticketing travel transaction."""

    trip_id: uuid.UUID = Field(..., description="Operational trip being traveled on")
    boarding_stop_id: uuid.UUID = Field(..., description="Passenger boarding stop")
    destination_stop_id: uuid.UUID = Field(..., description="Passenger destination stop")
    passenger_count: int = Field(1, ge=1, le=10, description="Total passengers in group (1-10)")
    passenger_names: list[str] | None = Field(
        None,
        description="Optional passenger names or labels for multi-passenger groups",
    )

    @model_validator(mode="after")
    def validate_stops_and_names(self) -> TicketCreateRequest:
        if self.boarding_stop_id == self.destination_stop_id:
            raise ValueError("Boarding stop and destination stop cannot be the same.")
        if self.passenger_names is not None and len(self.passenger_names) > self.passenger_count:
            raise ValueError(
                f"Number of passenger names ({len(self.passenger_names)}) exceeds "
                f"passenger_count ({self.passenger_count})."
            )
        return self


class TicketPassengerResponse(BaseModel):
    """Details of an individual passenger within a group ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    passenger_sequence: int
    name: str | None


class TicketResponse(BaseModel):
    """
    Authoritative ticket response containing immutable journey snapshots,
    calculated fare, and operational lifecycle state.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_number: str
    passenger_id: uuid.UUID
    trip_id: uuid.UUID
    route_id: uuid.UUID
    boarding_stop_id: uuid.UUID
    destination_stop_id: uuid.UUID
    passenger_count: int

    # Immutable historical audit snapshots
    route_number_snapshot: str
    boarding_stop_name_snapshot: str
    destination_stop_name_snapshot: str
    distance_km_snapshot: Decimal
    unit_fare: Decimal
    total_fare: Decimal
    currency: str
    fare_config_id_snapshot: uuid.UUID | None

    # State & Timestamps
    status: TicketStatus
    expires_at: datetime
    issued_at: datetime | None
    boarded_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime

    # Multi-passenger breakdown
    passengers: list[TicketPassengerResponse] = []


class TicketValidationResponse(BaseModel):
    """Operational ticket verification response for conductor or inspector."""

    model_config = ConfigDict(from_attributes=True)

    is_valid: bool
    ticket_number: str
    status: TicketStatus
    passenger_count: int
    route_number: str
    boarding_stop_name: str
    destination_stop_name: str
    total_fare: Decimal
    currency: str
    message: str

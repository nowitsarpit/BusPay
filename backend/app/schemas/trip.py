"""
Pydantic schemas for Trip operational management.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TripStatus
from app.schemas.bus import BusResponse
from app.schemas.device import DeviceResponse
from app.schemas.route import RouteResponse
from app.schemas.user import UserResponse


class TripCreateRequest(BaseModel):
    bus_id: uuid.UUID = Field(..., description="Operating physical bus ID")
    route_id: uuid.UUID = Field(..., description="Transit route ID")
    conductor_id: uuid.UUID | None = Field(default=None, description="Assigned conductor user ID")
    device_id: uuid.UUID | None = Field(default=None, description="Assigned conductor POS/terminal ID")
    scheduled_start_time: datetime | None = Field(default=None, description="Planned trip departure time")


class TripUpdateRequest(BaseModel):
    conductor_id: uuid.UUID | None = Field(default=None)
    device_id: uuid.UUID | None = Field(default=None)
    scheduled_start_time: datetime | None = Field(default=None)


class TripResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bus_id: uuid.UUID
    route_id: uuid.UUID
    conductor_id: uuid.UUID | None
    device_id: uuid.UUID | None
    status: TripStatus
    scheduled_start_time: datetime | None
    actual_start_time: datetime | None
    actual_end_time: datetime | None
    created_at: datetime
    updated_at: datetime

    # Embedded related entities where available
    bus: BusResponse | None = None
    route: RouteResponse | None = None
    conductor: UserResponse | None = None
    device: DeviceResponse | None = None

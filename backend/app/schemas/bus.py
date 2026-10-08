"""
Pydantic schemas for Bus and BusQRCode management.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import BusStatus


class BusQRCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bus_id: uuid.UUID
    code: str
    is_active: bool
    created_at: datetime


class BusCreateRequest(BaseModel):
    fleet_number: str = Field(..., min_length=2, max_length=50, description="Operator fleet ID (e.g. BUS-101)")
    registration_number: str = Field(..., min_length=2, max_length=50, description="License plate number")
    capacity: int = Field(default=40, ge=1, le=200, description="Total passenger capacity")
    model: str | None = Field(default=None, max_length=100, description="Bus vehicle model")


class BusUpdateRequest(BaseModel):
    fleet_number: str | None = Field(default=None, min_length=2, max_length=50)
    registration_number: str | None = Field(default=None, min_length=2, max_length=50)
    capacity: int | None = Field(default=None, ge=1, le=200)
    model: str | None = Field(default=None, max_length=100)


class BusStatusUpdateRequest(BaseModel):
    status: BusStatus


class BusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fleet_number: str
    registration_number: str
    status: BusStatus
    capacity: int
    model: str | None
    qr_code: BusQRCodeResponse | None = None
    created_at: datetime
    updated_at: datetime

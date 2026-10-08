"""
Pydantic schemas for Device management.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DeviceStatus


class DeviceCreateRequest(BaseModel):
    device_identifier: str = Field(..., min_length=4, max_length=100, description="Hardware fingerprint / unique device ID")
    name: str = Field(..., min_length=2, max_length=100, description="Device label/name")
    model: str | None = Field(default=None, max_length=100, description="Hardware model")


class DeviceAssignRequest(BaseModel):
    bus_id: uuid.UUID | None = Field(None, description="Bus ID to assign, or null to unassign")


class DeviceStatusUpdateRequest(BaseModel):
    status: DeviceStatus


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_identifier: str
    name: str
    model: str | None
    status: DeviceStatus
    assigned_bus_id: uuid.UUID | None
    registered_at: datetime
    assigned_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    updated_at: datetime

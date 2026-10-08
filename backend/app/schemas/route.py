"""
Pydantic schemas for Route, Stop, and RouteStop management.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RouteStatus, StopStatus


# ---------------------------------------------------------------------------
# Stop Schemas
# ---------------------------------------------------------------------------


class StopCreateRequest(BaseModel):
    stop_code: str = Field(..., min_length=2, max_length=50, description="Unique stop code (e.g. STP-101)")
    name: str = Field(..., min_length=2, max_length=150, description="Public stop name")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in degrees [-90, 90]")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in degrees [-180, 180]")


class StopUpdateRequest(BaseModel):
    stop_code: str | None = Field(default=None, min_length=2, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class StopStatusUpdateRequest(BaseModel):
    status: StopStatus


class StopResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    stop_code: str
    name: str
    latitude: float
    longitude: float
    status: StopStatus
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# RouteStop Association Schemas
# ---------------------------------------------------------------------------


class RouteStopCreateRequest(BaseModel):
    stop_id: uuid.UUID = Field(..., description="Target Stop ID")
    sequence: int = Field(..., ge=1, description="1-indexed sequence number (1, 2, 3...)")
    distance_from_origin_km: float = Field(
        ...,
        ge=0.0,
        description="Canonical cumulative distance in km from route origin stop (seq 1 must be 0.0)",
    )


class RouteStopUpdateRequest(BaseModel):
    sequence: int | None = Field(default=None, ge=1)
    distance_from_origin_km: float | None = Field(default=None, ge=0.0)
    is_active: bool | None = Field(default=None)


class RouteStopResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    route_id: uuid.UUID
    stop_id: uuid.UUID
    sequence: int
    distance_from_origin_km: float
    is_active: bool
    stop: StopResponse | None = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Route Schemas
# ---------------------------------------------------------------------------


class RouteCreateRequest(BaseModel):
    route_number: str = Field(..., min_length=1, max_length=50, description="Service route number (e.g. 335-E)")
    name: str = Field(..., min_length=2, max_length=200, description="Descriptive route name")
    description: str | None = Field(default=None, max_length=255)


class RouteUpdateRequest(BaseModel):
    route_number: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=255)


class RouteStatusUpdateRequest(BaseModel):
    status: RouteStatus


class RouteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    route_number: str
    name: str
    description: str | None
    status: RouteStatus
    route_stops: list[RouteStopResponse] = []
    created_at: datetime
    updated_at: datetime

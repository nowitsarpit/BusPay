"""
Location and Telemetry Schemas.

Covers:
- Ingestion telemetry payload from conductor device GPS
- Bus latest location response
- Route corridor position and next-stop intelligence response
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LocationIngestRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in degrees [-90.0, 90.0]")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in degrees [-180.0, 180.0]")
    speed_kmh: float | None = Field(None, ge=0.0, description="Speed in km/h (>= 0.0)")
    heading_degrees: float | None = Field(None, ge=0.0, le=360.0, description="Bearing in degrees [0.0, 360.0]")
    accuracy_meters: float | None = Field(None, ge=0.0, description="Horizontal accuracy radius in meters")
    timestamp: datetime = Field(..., description="GPS capture timestamp (ISO 8601)")


class LocationResponse(BaseModel):
    bus_id: uuid.UUID
    device_id: uuid.UUID
    trip_id: uuid.UUID | None = None
    latitude: float
    longitude: float
    speed_kmh: float | None = None
    heading_degrees: float | None = None
    accuracy_meters: float | None = None
    timestamp: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RoutePositionResponse(BaseModel):
    bus_id: uuid.UUID
    trip_id: uuid.UUID
    route_id: uuid.UUID
    latitude: float
    longitude: float
    speed_kmh: float | None = None
    heading_degrees: float | None = None
    nearest_stop_id: uuid.UUID
    nearest_stop_name: str
    nearest_stop_distance_meters: float
    current_stop_sequence: int
    next_stop_id: uuid.UUID | None = None
    next_stop_name: str | None = None
    confidence: Literal["HIGH", "MEDIUM", "LOW", "OFF_ROUTE"]
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)

"""
Location and Telemetry API Endpoints.

Sprint 10:
- POST /api/v1/location/ingest: Real-time GPS ingestion from authorized conductor hardware
- GET  /api/v1/location/bus/{bus_id}/latest: Latest GPS coordinate for a bus
- GET  /api/v1/location/trip/{trip_id}/position: Geodesic route corridor positioning, nearest stop, next stop
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.core.database import get_db_session
from app.models.user import User
from app.schemas.location import (
    LocationIngestRequest,
    LocationResponse,
    RoutePositionResponse,
)
from app.services.location_service import LocationService

router = APIRouter(prefix="/location", tags=["Location & Telemetry"])


@router.post(
    "/ingest",
    response_model=LocationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest GPS telemetry from operational conductor terminal",
)
async def ingest_location(
    payload: LocationIngestRequest,
    x_device_identifier: Annotated[str, Header(alias="X-Device-Identifier")],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> LocationResponse:
    """
    Ingest a real-time GPS coordinate ping from an authorized device.
    Associates telemetry with the assigned bus and active trip (if active).
    """
    return await LocationService.ingest_location(
        session=session,
        device_identifier=x_device_identifier,
        payload=payload,
    )


@router.get(
    "/bus/{bus_id}/latest",
    response_model=LocationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get latest real-time GPS coordinates for a bus",
)
async def get_latest_bus_location(
    bus_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LocationResponse:
    """Retrieve the most recent GPS telemetry point reported by the bus."""
    return await LocationService.get_latest_bus_location(
        session=session,
        bus_id=bus_id,
    )


@router.get(
    "/trip/{trip_id}/position",
    response_model=RoutePositionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get route-aware position, nearest stop, and next stop for an active trip",
)
async def get_trip_route_position(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> RoutePositionResponse:
    """
    Computes geodesic distance against all stops along the trip's route corridor.
    Determines nearest stop, current corridor sequence, next stop, and confidence level.
    """
    return await LocationService.get_trip_route_position(
        session=session,
        trip_id=trip_id,
    )

"""
Trip management API endpoints.

Enforces Role-Based Access Control:
- Trip creation is restricted to ADMIN and SUPER_ADMIN.
- Trip operational transitions (activate, complete, cancel, update) are permitted for ADMIN, SUPER_ADMIN, and CONDUCTOR.
- Trip inspection and active-trip lookups are permitted for all authenticated users.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import TripStatus, UserRole
from app.schemas.trip import TripCreateRequest, TripResponse, TripUpdateRequest
from app.services.trip_service import TripService

router = APIRouter(prefix="/trips", tags=["Trips"])


@router.post(
    "",
    response_model=TripResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a new operational transit trip (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def create_trip(
    request: TripCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Schedule a trip connecting physical Bus, Route, and optional Conductor/Device."""
    service = TripService(session)
    return await service.create_trip(request)


@router.get(
    "",
    response_model=list[TripResponse],
    summary="List trips",
    dependencies=[Depends(get_current_user)],
)
async def list_trips(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    route_id: uuid.UUID | None = Query(None),
    bus_id: uuid.UUID | None = Query(None),
    status_filter: TripStatus | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[Any]:
    """List operational trips with optional filtering."""
    service = TripService(session)
    return await service.list_trips(
        route_id=route_id,
        bus_id=bus_id,
        status_filter=status_filter,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/active/by-bus/{bus_id}",
    response_model=TripResponse,
    summary="Resolve the current active trip for a physical bus",
    dependencies=[Depends(get_current_user)],
)
async def get_active_trip_by_bus(
    bus_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Resolve the current operational trip running on a physical bus.
    Enables future passenger workflow: QR -> Bus -> Active Trip -> Route.
    """
    service = TripService(session)
    trip = await service.get_active_trip_by_bus(bus_id)
    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No ACTIVE trip currently running on this bus.",
        )
    return trip


@router.get(
    "/{trip_id}",
    response_model=TripResponse,
    summary="Get trip by ID",
    dependencies=[Depends(get_current_user)],
)
async def get_trip_by_id(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve full operational details of a trip."""
    service = TripService(session)
    trip = await service.get_by_id(trip_id)
    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found.",
        )
    return trip


@router.patch(
    "/{trip_id}",
    response_model=TripResponse,
    summary="Update scheduled trip details (Admin / Conductor)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def update_trip(
    trip_id: uuid.UUID,
    request: TripUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update conductor/device assignment or scheduled time for a trip in SCHEDULED state."""
    service = TripService(session)
    trip = await service.get_by_id(trip_id)
    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found.",
        )
    return await service.update_trip(trip, request)


@router.post(
    "/{trip_id}/activate",
    response_model=TripResponse,
    summary="Activate trip (SCHEDULED -> ACTIVE) (Admin / Conductor)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def activate_trip(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Transition a scheduled trip to ACTIVE, enforcing bus conflict invariants."""
    service = TripService(session)
    return await service.activate_trip(trip_id)


@router.post(
    "/{trip_id}/complete",
    response_model=TripResponse,
    summary="Complete trip (ACTIVE -> COMPLETED) (Admin / Conductor)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def complete_trip(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Transition an active trip to COMPLETED."""
    service = TripService(session)
    return await service.complete_trip(trip_id)


@router.post(
    "/{trip_id}/cancel",
    response_model=TripResponse,
    summary="Cancel trip (Admin / Conductor)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def cancel_trip(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Cancel a scheduled or active trip."""
    service = TripService(session)
    return await service.cancel_trip(trip_id)

"""
Stop management API endpoints.

Enforces Role-Based Access Control:
- Mutations require ADMIN or SUPER_ADMIN.
- Passengers and Conductors can view stops.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import StopStatus, UserRole
from app.schemas.route import (
    StopCreateRequest,
    StopResponse,
    StopStatusUpdateRequest,
    StopUpdateRequest,
)
from app.services.route_service import RouteService

router = APIRouter(prefix="/stops", tags=["Stops"])


@router.post(
    "",
    response_model=StopResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new public transport stop (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def create_stop(
    request: StopCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Create a new geographic transit stop."""
    service = RouteService(session)
    return await service.create_stop(request)


@router.get(
    "",
    response_model=list[StopResponse],
    summary="List stops",
    dependencies=[Depends(get_current_user)],
)
async def list_stops(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: StopStatus | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[Any]:
    """List stops with optional status filtering."""
    service = RouteService(session)
    return await service.list_stops(status_filter=status_filter, offset=offset, limit=limit)


@router.get(
    "/{stop_id}",
    response_model=StopResponse,
    summary="Get stop by ID",
    dependencies=[Depends(get_current_user)],
)
async def get_stop_by_id(
    stop_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve details of a single transport stop."""
    service = RouteService(session)
    stop = await service.get_stop_by_id(stop_id)
    if not stop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found.",
        )
    return stop


@router.patch(
    "/{stop_id}",
    response_model=StopResponse,
    summary="Update stop details (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_stop(
    stop_id: uuid.UUID,
    request: StopUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update stop name, coordinates, or code."""
    service = RouteService(session)
    stop = await service.get_stop_by_id(stop_id)
    if not stop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found.",
        )
    return await service.update_stop(stop, request)


@router.patch(
    "/{stop_id}/status",
    response_model=StopResponse,
    summary="Update stop status (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_stop_status(
    stop_id: uuid.UUID,
    request: StopStatusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update stop operational status (ACTIVE, INACTIVE)."""
    service = RouteService(session)
    stop = await service.get_stop_by_id(stop_id)
    if not stop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found.",
        )
    return await service.update_stop_status(stop, request.status)

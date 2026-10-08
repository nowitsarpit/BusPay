"""
Bus management API endpoints.

Enforces Role-Based Access Control:
- Bus creation, updates, status changes, and QR regeneration are strictly restricted to ADMIN and SUPER_ADMIN.
- Passengers and Conductors can view bus information, but cannot mutate fleet data.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import BusStatus, UserRole
from app.models.user import User
from app.schemas.bus import (
    BusCreateRequest,
    BusQRCodeResponse,
    BusResponse,
    BusStatusUpdateRequest,
    BusUpdateRequest,
)
from app.services.bus_service import BusService

router = APIRouter(prefix="/buses", tags=["Buses"])


@router.post(
    "",
    response_model=BusResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new physical bus (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def create_bus(
    request: BusCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Create a new physical bus and generate its static QR identity."""
    bus_service = BusService(session)
    return await bus_service.create_bus(request)


@router.get(
    "",
    response_model=list[BusResponse],
    summary="List fleet buses",
    dependencies=[Depends(get_current_user)],
)
async def list_buses(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: BusStatus | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[Any]:
    """List fleet buses with optional status filtering and pagination."""
    bus_service = BusService(session)
    return await bus_service.list_buses(status_filter=status_filter, offset=offset, limit=limit)


@router.get(
    "/resolve-qr/{code}",
    response_model=BusResponse,
    summary="Resolve physical bus from QR code identity",
    dependencies=[Depends(get_current_user)],
)
async def resolve_bus_from_qr(
    code: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Resolve physical bus details from static QR code.
    Enforces the domain rule: QR identifies the physical bus, not a route or trip.
    """
    bus_service = BusService(session)
    bus = await bus_service.get_by_qr_code(code)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found for the provided QR code or QR code is inactive.",
        )
    return bus


@router.get(
    "/{bus_id}",
    response_model=BusResponse,
    summary="Get bus by ID",
    dependencies=[Depends(get_current_user)],
)
async def get_bus_by_id(
    bus_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve detailed information about a physical bus."""
    bus_service = BusService(session)
    bus = await bus_service.get_by_id(bus_id)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found.",
        )
    return bus


@router.patch(
    "/{bus_id}",
    response_model=BusResponse,
    summary="Update bus details (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_bus(
    bus_id: uuid.UUID,
    request: BusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update bus attributes (fleet number, registration number, capacity, model)."""
    bus_service = BusService(session)
    bus = await bus_service.get_by_id(bus_id)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found.",
        )
    return await bus_service.update_bus(bus, request)


@router.patch(
    "/{bus_id}/status",
    response_model=BusResponse,
    summary="Update bus operational status (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_bus_status(
    bus_id: uuid.UUID,
    request: BusStatusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update bus operational lifecycle status."""
    bus_service = BusService(session)
    bus = await bus_service.get_by_id(bus_id)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found.",
        )
    return await bus_service.update_status(bus, request.status)


@router.get(
    "/{bus_id}/qr",
    response_model=BusQRCodeResponse,
    summary="Get static QR code for bus",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def get_bus_qr_code(
    bus_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve the static physical QR code identity assigned to a bus."""
    bus_service = BusService(session)
    bus = await bus_service.get_by_id(bus_id)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found.",
        )
    if not bus.qr_code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No QR code is currently associated with this bus.",
        )
    return bus.qr_code


@router.post(
    "/{bus_id}/qr/regenerate",
    response_model=BusQRCodeResponse,
    summary="Regenerate static physical QR code (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def regenerate_bus_qr_code(
    bus_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Regenerate bus QR code (used when physical vehicle sticker is replaced)."""
    bus_service = BusService(session)
    bus = await bus_service.get_by_id(bus_id)
    if not bus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found.",
        )
    return await bus_service.regenerate_qr_code(bus)

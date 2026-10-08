"""
Device management API endpoints.

Enforces Role-Based Access Control:
- Conductor device provisioning, assignment, and revocation are restricted to ADMIN and SUPER_ADMIN.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import require_roles
from app.core.database import get_db_session
from app.models.enums import DeviceStatus, UserRole
from app.schemas.device import (
    DeviceAssignRequest,
    DeviceCreateRequest,
    DeviceResponse,
    DeviceStatusUpdateRequest,
)
from app.services.device_service import DeviceService

router = APIRouter(
    prefix="/devices",
    tags=["Devices"],
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new conductor device (Admin only)",
)
async def register_device(
    request: DeviceCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Register a new conductor-side POS / mobile terminal."""
    device_service = DeviceService(session)
    return await device_service.register_device(request)


@router.get(
    "",
    response_model=list[DeviceResponse],
    summary="List registered devices (Admin only)",
)
async def list_devices(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: DeviceStatus | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[Any]:
    """List registered devices with optional status filtering."""
    device_service = DeviceService(session)
    return await device_service.list_devices(status_filter=status_filter, offset=offset, limit=limit)


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    summary="Get device by ID (Admin only)",
)
async def get_device_by_id(
    device_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve details of a registered device."""
    device_service = DeviceService(session)
    device = await device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found.",
        )
    return device


@router.post(
    "/{device_id}/assign",
    response_model=DeviceResponse,
    summary="Assign device to a physical bus (Admin only)",
)
async def assign_device(
    device_id: uuid.UUID,
    request: DeviceAssignRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Assign or unassign a device to/from a physical bus."""
    device_service = DeviceService(session)
    device = await device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found.",
        )
    return await device_service.assign_device(device, request.bus_id)


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    summary="Update device operational status (Admin only)",
)
async def update_device_status(
    device_id: uuid.UUID,
    request: DeviceStatusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update device status (PENDING, ACTIVE, REVOKED). Revocation unassigns device."""
    device_service = DeviceService(session)
    device = await device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found.",
        )
    return await device_service.update_status(device, request.status)

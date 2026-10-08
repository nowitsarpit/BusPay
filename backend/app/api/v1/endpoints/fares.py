"""
Fare Engine API endpoints.

ROUTING & AUTHORIZATION:
- POST /calculate:
  Accessible to any authenticated user (Passenger, Conductor, Admin).
  Authoritatively calculates the journey fare on the backend.
- Configurations endpoints:
  CRUD and activation of data-driven tariffs.
  Modification is strictly restricted to ADMIN and SUPER_ADMIN roles.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import UserRole
from app.schemas.fare import (
    FareCalculateRequest,
    FareCalculateResponse,
    FareConfigCreateRequest,
    FareConfigResponse,
)
from app.services.fare_service import FareService

router = APIRouter(prefix="/fares", tags=["Fares"])


@router.post(
    "/calculate",
    response_model=FareCalculateResponse,
    summary="Authoritatively calculate journey fare",
    dependencies=[Depends(get_current_user)],
)
async def calculate_fare(
    request: FareCalculateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> FareCalculateResponse:
    """
    Authoritative backend fare calculation.

    Takes boarding stop, destination stop, and route identifier.
    Derives canonical distance and applies the active fare configuration policy.
    Never accepts or trusts client-supplied price estimates.
    """
    service = FareService(session)
    return await service.calculate_fare(request)


@router.post(
    "/configurations",
    response_model=FareConfigResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a fare policy configuration (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def create_fare_configuration(
    request: FareConfigCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> FareConfigResponse:
    """Create a new data-driven fare configuration."""
    service = FareService(session)
    return await service.create_configuration(request)


@router.get(
    "/configurations",
    response_model=list[FareConfigResponse],
    summary="List fare configurations",
    dependencies=[Depends(get_current_user)],
)
async def list_fare_configurations(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    route_id: uuid.UUID | None = Query(None, description="Filter by route applicability"),
    is_active: bool | None = Query(None, description="Filter by active status"),
) -> Sequence[FareConfigResponse]:
    """Retrieve existing fare configurations."""
    service = FareService(session)
    return await service.list_configurations(route_id=route_id, is_active=is_active)


@router.get(
    "/configurations/{config_id}",
    response_model=FareConfigResponse,
    summary="Get fare configuration by ID",
    dependencies=[Depends(get_current_user)],
)
async def get_fare_configuration(
    config_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> FareConfigResponse:
    """Retrieve details of a specific fare policy."""
    service = FareService(session)
    config = await service.get_configuration(config_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fare configuration not found.",
        )
    return config


@router.patch(
    "/configurations/{config_id}/activate",
    response_model=FareConfigResponse,
    summary="Activate a fare configuration (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def activate_fare_configuration(
    config_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> FareConfigResponse:
    """Activate a tariff policy and deactivate conflicting active configs in the same scope."""
    service = FareService(session)
    return await service.activate_configuration(config_id)

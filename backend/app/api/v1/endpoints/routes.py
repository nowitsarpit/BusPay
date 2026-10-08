"""
Route and RouteStop management API endpoints.

Enforces Role-Based Access Control:
- Mutations require ADMIN or SUPER_ADMIN.
- Viewing routes and ordered stops is permitted for authenticated users.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession


from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import RouteStatus, UserRole
from app.schemas.route import (
    RouteCreateRequest,
    RouteResponse,
    RouteStatusUpdateRequest,
    RouteStopCreateRequest,
    RouteStopResponse,
    RouteStopUpdateRequest,
    RouteUpdateRequest,
)
from app.services.route_service import RouteService

router = APIRouter(prefix="/routes", tags=["Routes"])


# ---------------------------------------------------------------------------
# Route endpoints
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=RouteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new transit route (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def create_route(
    request: RouteCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Create a new public transport service route."""
    service = RouteService(session)
    return await service.create_route(request)


@router.get(
    "",
    response_model=list[RouteResponse],
    summary="List routes",
    dependencies=[Depends(get_current_user)],
)
async def list_routes(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: RouteStatus | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[Any]:
    """List service routes with optional status filtering."""
    service = RouteService(session)
    return await service.list_routes(status_filter=status_filter, offset=offset, limit=limit)


@router.get(
    "/{route_id}",
    response_model=RouteResponse,
    summary="Get route by ID with ordered stops",
    dependencies=[Depends(get_current_user)],
)
async def get_route_by_id(
    route_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Retrieve full details of a route, including stops in sequential order."""
    service = RouteService(session)
    route = await service.get_route_by_id(route_id)
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found.",
        )
    return route


@router.patch(
    "/{route_id}",
    response_model=RouteResponse,
    summary="Update route details (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_route(
    route_id: uuid.UUID,
    request: RouteUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update route title, description, or service number."""
    service = RouteService(session)
    route = await service.get_route_by_id(route_id)
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found.",
        )
    return await service.update_route(route, request)


@router.patch(
    "/{route_id}/status",
    response_model=RouteResponse,
    summary="Update route operational status (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_route_status(
    route_id: uuid.UUID,
    request: RouteStatusUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Update route operational status (ACTIVE, INACTIVE)."""
    service = RouteService(session)
    route = await service.get_route_by_id(route_id)
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found.",
        )
    return await service.update_route_status(route, request.status)


# ---------------------------------------------------------------------------
# RouteStop Association endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/{route_id}/stops",
    response_model=RouteStopResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a stop to a route with sequence and distance (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def add_stop_to_route(
    route_id: uuid.UUID,
    request: RouteStopCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """
    Append or place a stop on a route at a deterministic sequence position
    with cumulative distance from route origin.
    """
    service = RouteService(session)
    return await service.add_stop_to_route(route_id, request)


@router.get(
    "/{route_id}/stops",
    response_model=list[RouteStopResponse],
    summary="List stops on a route in sequence order",
    dependencies=[Depends(get_current_user)],
)
async def list_route_stops(
    route_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Sequence[Any]:
    """Retrieve ordered sequence of stops along a route."""
    service = RouteService(session)
    return await service.list_route_stops(route_id)


@router.patch(
    "/{route_id}/stops/{stop_id}",
    response_model=RouteStopResponse,
    summary="Update a route-stop placement (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def update_route_stop(
    route_id: uuid.UUID,
    stop_id: uuid.UUID,
    request: RouteStopUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Any:
    """Modify sequence order or cumulative distance of a stop on a route."""
    service = RouteService(session)
    return await service.update_route_stop(route_id, stop_id, request)


@router.delete(
    "/{route_id}/stops/{stop_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Remove a stop from a route (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def remove_route_stop(
    route_id: uuid.UUID,
    stop_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    """Detach a stop from a route."""
    service = RouteService(session)
    await service.remove_route_stop(route_id, stop_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


"""
Ticketing Engine API endpoints.

AUTHORIZATION & IDOR GUARDS:
- POST /tickets:
  Accessible to authenticated users. Backend calculates fare authoritatively.
- GET /tickets/my:
  Lists only the authenticated passenger's own travel tickets.
- GET /tickets/{ticket_id} and /tickets/reference/{ticket_number}:
  IDOR protected: Passengers can only view their own tickets.
  Conductors and Administrators have operational inspection clearance.
- POST /tickets/{ticket_id}/cancel:
  Restricted to ticket owner or admin prior to boarding.
- GET /tickets/validate/{ticket_number}:
  Restricted to operational staff (Conductor, Admin).
"""

from __future__ import annotations

import uuid
from typing import Annotated, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.database import get_db_session
from app.models.enums import TicketStatus, UserRole
from app.models.user import User
from app.schemas.ticket import (
    TicketCreateRequest,
    TicketResponse,
    TicketValidationResponse,
)
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new travel ticket (Backend calculates fare)",
)
async def create_ticket(
    request: TicketCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TicketResponse:
    """
    Self-ticketing entrypoint.
    Creates a travel ticket in PAYMENT_PENDING status with an authoritative fare
    calculated by the backend FareEngine.
    """
    service = TicketService(session)
    return await service.create_ticket(passenger=current_user, request=request)


@router.get(
    "",
    response_model=list[TicketResponse],
    summary="List all operational tickets (Admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR))],
)
async def list_all_tickets(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    trip_id: uuid.UUID | None = Query(None, description="Filter by operational trip ID"),
    status_filter: TicketStatus | None = Query(None, alias="status", description="Filter by lifecycle status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[TicketResponse]:
    """List operational tickets with server-side pagination and filters."""
    service = TicketService(session)
    return await service.list_all_tickets(
        trip_id=trip_id,
        status_filter=status_filter,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/my",
    response_model=list[TicketResponse],
    summary="List authenticated passenger's tickets",
)
async def list_my_tickets(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: TicketStatus | None = Query(None, alias="status", description="Filter by status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> Sequence[TicketResponse]:
    """Retrieve personal ticket purchase history."""
    service = TicketService(session)
    return await service.list_passenger_tickets(
        passenger_id=current_user.id,
        status_filter=status_filter,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
    summary="Get ticket details by ID (IDOR protected)",
)
async def get_ticket_by_id(
    ticket_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TicketResponse:
    """Retrieve a single ticket with IDOR authorization verification."""
    service = TicketService(session)
    ticket = await service.get_ticket_by_id(ticket_id)
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    # IDOR Check: Non-admins and non-conductors can only view their own tickets
    if current_user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR}:
        if ticket.passenger_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this ticket.",
            )

    return ticket


@router.get(
    "/reference/{ticket_number}",
    response_model=TicketResponse,
    summary="Get ticket by public reference code (IDOR protected)",
)
async def get_ticket_by_reference(
    ticket_number: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TicketResponse:
    """Retrieve ticket details using human-readable public reference code."""
    service = TicketService(session)
    ticket = await service.get_ticket_by_reference(ticket_number)
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    # IDOR Check
    if current_user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.CONDUCTOR}:
        if ticket.passenger_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this ticket.",
            )

    return ticket


@router.post(
    "/{ticket_id}/cancel",
    response_model=TicketResponse,
    summary="Cancel a ticket prior to boarding",
)
async def cancel_ticket(
    ticket_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TicketResponse:
    """Cancel an unpaid or pre-boarding ticket."""
    service = TicketService(session)
    ticket = await service.get_ticket_by_id(ticket_id)
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    return await service.cancel_ticket(ticket, current_user)


@router.get(
    "/validate/{ticket_number}",
    response_model=TicketValidationResponse,
    summary="Conductor/Staff ticket validation for boarding",
    dependencies=[Depends(require_roles(UserRole.CONDUCTOR, UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def validate_ticket_for_boarding(
    ticket_number: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TicketValidationResponse:
    """Validate ticket status and authenticity on conductor terminal."""
    service = TicketService(session)
    return await service.validate_ticket(ticket_number, inspector=current_user)

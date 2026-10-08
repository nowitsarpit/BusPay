"""
Ticketing Engine Service.

DOMAIN RESPONSIBILITIES:
- Authoritative ticket creation with backend fare calculation.
- Zero client trust: Fare and journey details are determined from Route and FareEngine.
- State Machine transitions:
  CREATED -> PAYMENT_PENDING -> PAYMENT_VERIFICATION -> PAID -> ISSUED -> BOARDED -> COMPLETED
  Failure/Terminal: PAYMENT_FAILED, EXPIRED, CANCELLED.
- Single source of truth for payment expiration: Settings.TICKET_PAYMENT_EXPIRY_SECONDS.
- Immutable journey and fare snapshots for auditing.
- Multi-passenger support (1..N passengers under single ticket reference).
- Role-based authorization & IDOR defense.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.enums import TicketStatus, TripStatus, UserRole
from app.models.ticket import (
    InvalidTicketStateTransitionError,
    Ticket,
    TicketPassenger,
    generate_ticket_reference,
)
from app.models.trip import Trip
from app.models.user import User
from app.schemas.fare import FareCalculateRequest
from app.schemas.ticket import (
    TicketCreateRequest,
    TicketValidationResponse,
)
from app.services.fare_service import FareService


class TicketService:
    """Service handling ticket issuance, lifecycle transitions, and validation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    # -------------------------------------------------------------------------
    # Ticket Creation
    # -------------------------------------------------------------------------

    async def create_ticket(
        self,
        passenger: User,
        request: TicketCreateRequest,
    ) -> Ticket:
        """
        Create a new travel ticket in PAYMENT_PENDING state.
        Authoritatively calculates fare using FareService.
        Never trusts client-supplied pricing.
        """
        now = datetime.now(timezone.utc)

        # 1. Fetch and validate Trip
        trip = await self.session.get(Trip, request.trip_id)
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Trip '{request.trip_id}' not found.",
            )

        if trip.status not in {TripStatus.SCHEDULED, TripStatus.ACTIVE}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot purchase ticket for a trip in '{trip.status.value}' status.",
            )

        # 2. Authoritative Fare Calculation via FareEngine
        fare_service = FareService(self.session)
        try:
            fare_calc = await fare_service.calculate_fare(
                FareCalculateRequest(
                    route_id=trip.route_id,
                    boarding_stop_id=request.boarding_stop_id,
                    destination_stop_id=request.destination_stop_id,
                )
            )
        except HTTPException:
            # Re-raise domain validation errors from FareService (e.g. wrong stops, backward travel)
            raise

        unit_fare = fare_calc.final_fare
        total_fare = (unit_fare * Decimal(request.passenger_count)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # 3. Expiration calculation from central setting
        expires_at = now + timedelta(seconds=self.settings.TICKET_PAYMENT_EXPIRY_SECONDS)

        # 4. Create Ticket Record
        ticket = Ticket(
            ticket_number=generate_ticket_reference(),
            passenger_id=passenger.id,
            trip_id=trip.id,
            route_id=trip.route_id,
            boarding_stop_id=request.boarding_stop_id,
            destination_stop_id=request.destination_stop_id,
            passenger_count=request.passenger_count,
            route_number_snapshot=fare_calc.route_number,
            boarding_stop_name_snapshot=fare_calc.boarding_stop_name,
            destination_stop_name_snapshot=fare_calc.destination_stop_name,
            distance_km_snapshot=fare_calc.distance_km,
            unit_fare=unit_fare,
            total_fare=total_fare,
            currency=fare_calc.currency,
            fare_config_id_snapshot=fare_calc.fare_config_id,
            status=TicketStatus.PAYMENT_PENDING,
            expires_at=expires_at,
            created_at=now,
        )
        self.session.add(ticket)
        await self.session.flush()

        # 5. Populate Multi-Passenger Entries
        for seq in range(1, request.passenger_count + 1):
            name = None
            if request.passenger_names and seq <= len(request.passenger_names):
                name = request.passenger_names[seq - 1].strip()
            if not name:
                name = f"Passenger {seq}" if request.passenger_count > 1 else passenger.name

            passenger_item = TicketPassenger(
                ticket_id=ticket.id,
                passenger_sequence=seq,
                name=name,
                created_at=now,
            )
            self.session.add(passenger_item)

        await self.session.commit()
        await self.session.refresh(ticket)
        return ticket

    # -------------------------------------------------------------------------
    # Ticket Retrieval & Dynamic Expiration Evaluation
    # -------------------------------------------------------------------------

    async def get_ticket_by_id(self, ticket_id: uuid.UUID) -> Ticket | None:
        """Fetch ticket by UUID and evaluate dynamic expiration."""
        query = (
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .options(
                selectinload(Ticket.passengers),
                selectinload(Ticket.trip),
                selectinload(Ticket.route),
            )
        )
        res = await self.session.execute(query)
        ticket = res.scalar_one_or_none()
        if ticket:
            await self._check_and_apply_expiration(ticket)
        return ticket

    async def get_ticket_by_reference(self, ticket_number: str) -> Ticket | None:
        """Fetch ticket by public ticket reference and evaluate dynamic expiration."""
        query = (
            select(Ticket)
            .where(Ticket.ticket_number == ticket_number)
            .options(
                selectinload(Ticket.passengers),
                selectinload(Ticket.trip),
                selectinload(Ticket.route),
            )
        )
        res = await self.session.execute(query)
        ticket = res.scalar_one_or_none()
        if ticket:
            await self._check_and_apply_expiration(ticket)
        return ticket

    async def list_passenger_tickets(
        self,
        passenger_id: uuid.UUID,
        status_filter: TicketStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Ticket]:
        """List tickets belonging to a specific passenger account with pagination."""
        query = (
            select(Ticket)
            .where(Ticket.passenger_id == passenger_id)
            .options(selectinload(Ticket.passengers))
            .order_by(Ticket.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if status_filter is not None:
            query = query.where(Ticket.status == status_filter)

        res = await self.session.execute(query)
        tickets = res.scalars().all()
        for t in tickets:
            await self._check_and_apply_expiration(t)
        return tickets

    async def list_all_tickets(
        self,
        trip_id: uuid.UUID | None = None,
        status_filter: TicketStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Ticket]:
        """List tickets across the system with pagination and optional filters."""
        query = (
            select(Ticket)
            .options(selectinload(Ticket.passengers))
            .order_by(Ticket.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if trip_id is not None:
            query = query.where(Ticket.trip_id == trip_id)
        if status_filter is not None:
            query = query.where(Ticket.status == status_filter)

        res = await self.session.execute(query)
        tickets = res.scalars().all()
        for t in tickets:
            await self._check_and_apply_expiration(t)
        return tickets

    async def _check_and_apply_expiration(self, ticket: Ticket) -> None:
        """Dynamically mark ticket as EXPIRED if unpaid and past expiration timestamp."""
        if ticket.status in {TicketStatus.CREATED, TicketStatus.PAYMENT_PENDING}:
            now = datetime.now(timezone.utc)
            expires_at = ticket.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if now >= expires_at:
                ticket.status = TicketStatus.EXPIRED
                await self.session.commit()
                await self.session.refresh(ticket)

    # -------------------------------------------------------------------------
    # State Machine Transitions
    # -------------------------------------------------------------------------

    async def transition_ticket(
        self,
        ticket: Ticket,
        target_status: TicketStatus,
    ) -> Ticket:
        """
        Transition ticket to a new state enforcing the authoritative state machine.
        Raises HTTPException 400 on invalid or expired transitions.
        """
        now = datetime.now(timezone.utc)
        try:
            ticket.transition_to(target_status, now=now)
        except InvalidTicketStateTransitionError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            )

        await self.session.commit()
        await self.session.refresh(ticket)
        return ticket

    async def cancel_ticket(self, ticket: Ticket, current_user: User) -> Ticket:
        """
        Cancel a ticket.
        Allowed for ticket owner or administrators before boarding.
        """
        # IDOR check
        if current_user.role not in {UserRole.ADMIN, UserRole.SUPER_ADMIN}:
            if ticket.passenger_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to cancel this ticket.",
                )

        if ticket.status in {TicketStatus.BOARDED, TicketStatus.COMPLETED}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel a ticket that is already '{ticket.status.value}'.",
            )

        return await self.transition_ticket(ticket, TicketStatus.CANCELLED)

    # -------------------------------------------------------------------------
    # Operational Conductor Validation
    # -------------------------------------------------------------------------

    async def validate_ticket(
        self,
        ticket_number: str,
        inspector: User,
    ) -> TicketValidationResponse:
        """
        Operational ticket validation for conductor or transit inspector.
        Verifies ticket authenticity, trip validity, and current lifecycle state.
        """
        ticket = await self.get_ticket_by_reference(ticket_number)
        if not ticket:
            return TicketValidationResponse(
                is_valid=False,
                ticket_number=ticket_number,
                status=TicketStatus.CANCELLED,
                passenger_count=0,
                route_number="N/A",
                boarding_stop_name="N/A",
                destination_stop_name="N/A",
                total_fare=Decimal("0.00"),
                currency="INR",
                message="Ticket reference does not exist.",
            )

        if ticket.status == TicketStatus.ISSUED:
            return TicketValidationResponse(
                is_valid=True,
                ticket_number=ticket.ticket_number,
                status=ticket.status,
                passenger_count=ticket.passenger_count,
                route_number=ticket.route_number_snapshot,
                boarding_stop_name=ticket.boarding_stop_name_snapshot,
                destination_stop_name=ticket.destination_stop_name_snapshot,
                total_fare=ticket.total_fare,
                currency=ticket.currency,
                message="Ticket is valid and ready for boarding.",
            )
        elif ticket.status == TicketStatus.BOARDED:
            return TicketValidationResponse(
                is_valid=True,
                ticket_number=ticket.ticket_number,
                status=ticket.status,
                passenger_count=ticket.passenger_count,
                route_number=ticket.route_number_snapshot,
                boarding_stop_name=ticket.boarding_stop_name_snapshot,
                destination_stop_name=ticket.destination_stop_name_snapshot,
                total_fare=ticket.total_fare,
                currency=ticket.currency,
                message="Passenger has already boarded.",
            )
        else:
            return TicketValidationResponse(
                is_valid=False,
                ticket_number=ticket.ticket_number,
                status=ticket.status,
                passenger_count=ticket.passenger_count,
                route_number=ticket.route_number_snapshot,
                boarding_stop_name=ticket.boarding_stop_name_snapshot,
                destination_stop_name=ticket.destination_stop_name_snapshot,
                total_fare=ticket.total_fare,
                currency=ticket.currency,
                message=f"Ticket is invalid for boarding (Status: {ticket.status.value}).",
            )

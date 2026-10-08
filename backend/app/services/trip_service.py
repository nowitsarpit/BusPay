"""
Trip service: manages transit trip lifecycle, assignment validation, and operational state machine.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.bus import Bus
from app.models.device import Device
from app.models.enums import (
    BusStatus,
    DeviceStatus,
    RouteStatus,
    TripStatus,
    UserRole,
    UserStatus,
)
from app.models.route import Route, RouteStop
from app.models.trip import Trip
from app.models.user import User
from app.schemas.trip import TripCreateRequest, TripUpdateRequest


class TripService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, trip_id: uuid.UUID) -> Trip | None:
        result = await self.session.execute(
            select(Trip)
            .options(
                selectinload(Trip.bus).selectinload(Bus.qr_code),
                selectinload(Trip.route)
                .selectinload(Route.route_stops)
                .selectinload(RouteStop.stop),
                selectinload(Trip.conductor),
                selectinload(Trip.device),
            )
            .where(Trip.id == trip_id)
        )
        return result.scalar_one_or_none()

    async def get_active_trip_by_bus(self, bus_id: uuid.UUID) -> Trip | None:
        """
        Resolve the single currently active trip for a physical bus.
        Essential foundation for future QR code scan resolution:
            QR -> Bus -> Active Trip -> Route.
        """
        result = await self.session.execute(
            select(Trip)
            .options(
                selectinload(Trip.bus).selectinload(Bus.qr_code),
                selectinload(Trip.route)
                .selectinload(Route.route_stops)
                .selectinload(RouteStop.stop),
                selectinload(Trip.conductor),
                selectinload(Trip.device),
            )
            .where(Trip.bus_id == bus_id, Trip.status == TripStatus.ACTIVE)
        )
        return result.scalar_one_or_none()

    async def create_trip(self, request: TripCreateRequest) -> Trip:
        # 1. Validate Bus
        bus = await self.session.get(Bus, request.bus_id)
        if not bus:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Bus not found.",
            )
        if bus.status in (BusStatus.MAINTENANCE, BusStatus.OUT_OF_SERVICE):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot schedule trip for bus with status '{bus.status.value}'.",
            )

        # 2. Validate Route
        route_result = await self.session.execute(
            select(Route)
            .options(selectinload(Route.route_stops))
            .where(Route.id == request.route_id)
        )
        route = route_result.scalar_one_or_none()
        if not route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Route not found.",
            )
        if route.status != RouteStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot schedule trip on an inactive route.",
            )

        # 3. Validate Conductor (if assigned)
        if request.conductor_id is not None:
            conductor = await self.session.get(User, request.conductor_id)
            if not conductor:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conductor user not found.",
                )
            if conductor.role != UserRole.CONDUCTOR:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned user does not have the CONDUCTOR role.",
                )
            if conductor.status != UserStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Assigned conductor account is {conductor.status.value.lower()}.",
                )

        # 4. Validate Device (if assigned)
        if request.device_id is not None:
            device = await self.session.get(Device, request.device_id)
            if not device:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Device not found.",
                )
            if device.status == DeviceStatus.REVOKED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot assign a revoked device to a trip.",
                )

        trip = Trip(
            id=uuid.uuid4(),
            bus_id=request.bus_id,
            route_id=request.route_id,
            conductor_id=request.conductor_id,
            device_id=request.device_id,
            status=TripStatus.SCHEDULED,
            scheduled_start_time=request.scheduled_start_time,
        )
        self.session.add(trip)
        await self.session.commit()
        return await self.get_by_id(trip.id)  # type: ignore[return-value]

    async def list_trips(
        self,
        route_id: uuid.UUID | None = None,
        bus_id: uuid.UUID | None = None,
        status_filter: TripStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Trip]:
        query = (
            select(Trip)
            .options(
                selectinload(Trip.bus).selectinload(Bus.qr_code),
                selectinload(Trip.route)
                .selectinload(Route.route_stops)
                .selectinload(RouteStop.stop),
                selectinload(Trip.conductor),
                selectinload(Trip.device),
            )
            .order_by(Trip.created_at.desc())
        )
        if route_id:
            query = query.where(Trip.route_id == route_id)
        if bus_id:
            query = query.where(Trip.bus_id == bus_id)
        if status_filter:
            query = query.where(Trip.status == status_filter)

        result = await self.session.execute(query.offset(offset).limit(limit))
        return result.scalars().all()

    async def update_trip(self, trip: Trip, request: TripUpdateRequest) -> Trip:
        if trip.status != TripStatus.SCHEDULED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot modify trip details when status is '{trip.status.value}'.",
            )

        if request.conductor_id is not None:
            conductor = await self.session.get(User, request.conductor_id)
            if not conductor or conductor.role != UserRole.CONDUCTOR:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid conductor specified.",
                )
            trip.conductor_id = request.conductor_id

        if request.device_id is not None:
            device = await self.session.get(Device, request.device_id)
            if not device or device.status == DeviceStatus.REVOKED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid device specified.",
                )
            trip.device_id = request.device_id

        if request.scheduled_start_time is not None:
            trip.scheduled_start_time = request.scheduled_start_time

        await self.session.commit()
        return await self.get_by_id(trip.id)  # type: ignore[return-value]

    async def activate_trip(self, trip_id: uuid.UUID) -> Trip:
        trip = await self.get_by_id(trip_id)
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trip not found.",
            )

        # Lifecycle State Machine: can only activate from SCHEDULED
        if trip.status != TripStatus.SCHEDULED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid state transition: Cannot activate trip from '{trip.status.value}'.",
            )

        # Invariant: Route must have at least 1 stop configured
        if not trip.route.route_stops:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot activate trip: Associated route has no configured stops.",
            )

        # Invariant: Physical bus can have at most ONE active trip!
        existing_active = await self.get_active_trip_by_bus(trip.bus_id)
        if existing_active and existing_active.id != trip.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Bus {trip.bus.fleet_number} already has an ACTIVE trip (Trip ID {existing_active.id}). "
                    "The current trip must be completed or cancelled before activating a new one."
                ),
            )

        # Transition to ACTIVE
        trip.status = TripStatus.ACTIVE
        trip.actual_start_time = datetime.now(timezone.utc)
        trip.bus.status = BusStatus.IN_SERVICE

        await self.session.commit()
        return await self.get_by_id(trip.id)  # type: ignore[return-value]

    async def complete_trip(self, trip_id: uuid.UUID) -> Trip:
        trip = await self.get_by_id(trip_id)
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trip not found.",
            )

        # Lifecycle State Machine: can only complete from ACTIVE
        if trip.status != TripStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid state transition: Cannot complete trip from '{trip.status.value}'.",
            )

        trip.status = TripStatus.COMPLETED
        trip.actual_end_time = datetime.now(timezone.utc)
        trip.bus.status = BusStatus.ACTIVE

        await self.session.commit()
        return await self.get_by_id(trip.id)  # type: ignore[return-value]

    async def cancel_trip(self, trip_id: uuid.UUID) -> Trip:
        trip = await self.get_by_id(trip_id)
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trip not found.",
            )

        # Lifecycle State Machine: can cancel from SCHEDULED or ACTIVE
        if trip.status not in (TripStatus.SCHEDULED, TripStatus.ACTIVE):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid state transition: Cannot cancel trip from terminal state '{trip.status.value}'.",
            )

        trip.status = TripStatus.CANCELLED
        trip.actual_end_time = datetime.now(timezone.utc)
        trip.bus.status = BusStatus.ACTIVE

        await self.session.commit()
        return await self.get_by_id(trip.id)  # type: ignore[return-value]

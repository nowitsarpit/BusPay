"""
Route and Stop service: encapsulates transit network data models, sequencing invariants,
and distance calculations.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import RouteStatus, StopStatus
from app.models.route import Route, RouteStop, Stop
from app.schemas.route import (
    RouteCreateRequest,
    RouteStopCreateRequest,
    RouteStopUpdateRequest,
    RouteUpdateRequest,
    StopCreateRequest,
    StopUpdateRequest,
)


class RouteService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -----------------------------------------------------------------------
    # Stop operations
    # -----------------------------------------------------------------------

    async def get_stop_by_id(self, stop_id: uuid.UUID) -> Stop | None:
        result = await self.session.execute(
            select(Stop).where(Stop.id == stop_id)
        )
        return result.scalar_one_or_none()

    async def get_stop_by_code(self, stop_code: str) -> Stop | None:
        result = await self.session.execute(
            select(Stop).where(Stop.stop_code == stop_code.strip().upper())
        )
        return result.scalar_one_or_none()

    async def create_stop(self, request: StopCreateRequest) -> Stop:
        clean_code = request.stop_code.strip().upper()
        existing = await self.get_stop_by_code(clean_code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Stop with code '{clean_code}' already exists.",
            )

        stop = Stop(
            id=uuid.uuid4(),
            stop_code=clean_code,
            name=request.name.strip(),
            latitude=request.latitude,
            longitude=request.longitude,
            status=StopStatus.ACTIVE,
        )
        self.session.add(stop)
        await self.session.commit()
        await self.session.refresh(stop)
        return stop

    async def list_stops(
        self,
        status_filter: StopStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Stop]:
        query = select(Stop).order_by(Stop.name.asc())
        if status_filter:
            query = query.where(Stop.status == status_filter)
        result = await self.session.execute(query.offset(offset).limit(limit))
        return result.scalars().all()

    async def update_stop(self, stop: Stop, request: StopUpdateRequest) -> Stop:
        if request.stop_code is not None:
            clean_code = request.stop_code.strip().upper()
            if clean_code != stop.stop_code:
                existing = await self.get_stop_by_code(clean_code)
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Stop code '{clean_code}' is already in use.",
                    )
                stop.stop_code = clean_code

        if request.name is not None:
            stop.name = request.name.strip()
        if request.latitude is not None:
            stop.latitude = request.latitude
        if request.longitude is not None:
            stop.longitude = request.longitude

        await self.session.commit()
        await self.session.refresh(stop)
        return stop

    async def update_stop_status(self, stop: Stop, new_status: StopStatus) -> Stop:
        stop.status = new_status
        await self.session.commit()
        await self.session.refresh(stop)
        return stop

    # -----------------------------------------------------------------------
    # Route operations
    # -----------------------------------------------------------------------

    async def get_route_by_id(self, route_id: uuid.UUID) -> Route | None:
        result = await self.session.execute(
            select(Route)
            .options(
                selectinload(Route.route_stops).selectinload(RouteStop.stop)
            )
            .where(Route.id == route_id)
        )
        return result.scalar_one_or_none()

    async def get_route_by_number(self, route_number: str) -> Route | None:
        result = await self.session.execute(
            select(Route).where(Route.route_number == route_number.strip().upper())
        )
        return result.scalar_one_or_none()

    async def create_route(self, request: RouteCreateRequest) -> Route:
        clean_num = request.route_number.strip().upper()
        existing = await self.get_route_by_number(clean_num)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Route with number '{clean_num}' already exists.",
            )

        route = Route(
            id=uuid.uuid4(),
            route_number=clean_num,
            name=request.name.strip(),
            description=request.description.strip() if request.description else None,
            status=RouteStatus.ACTIVE,
        )
        self.session.add(route)
        await self.session.commit()
        await self.session.refresh(route, ["route_stops"])
        return route

    async def list_routes(
        self,
        status_filter: RouteStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Route]:
        query = (
            select(Route)
            .options(selectinload(Route.route_stops).selectinload(RouteStop.stop))
            .order_by(Route.route_number.asc())
        )
        if status_filter:
            query = query.where(Route.status == status_filter)
        result = await self.session.execute(query.offset(offset).limit(limit))
        return result.scalars().all()

    async def update_route(self, route: Route, request: RouteUpdateRequest) -> Route:
        if request.route_number is not None:
            clean_num = request.route_number.strip().upper()
            if clean_num != route.route_number:
                existing = await self.get_route_by_number(clean_num)
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Route number '{clean_num}' is already in use.",
                    )
                route.route_number = clean_num

        if request.name is not None:
            route.name = request.name.strip()
        if request.description is not None:
            route.description = request.description.strip()

        await self.session.commit()
        await self.session.refresh(route, ["route_stops"])
        return route

    async def update_route_status(self, route: Route, new_status: RouteStatus) -> Route:
        route.status = new_status
        await self.session.commit()
        await self.session.refresh(route, ["route_stops"])
        return route

    # -----------------------------------------------------------------------
    # RouteStop Association operations
    # -----------------------------------------------------------------------

    async def get_route_stop(self, route_id: uuid.UUID, stop_id: uuid.UUID) -> RouteStop | None:
        result = await self.session.execute(
            select(RouteStop)
            .options(selectinload(RouteStop.stop))
            .where(RouteStop.route_id == route_id, RouteStop.stop_id == stop_id)
        )
        return result.scalar_one_or_none()

    async def add_stop_to_route(
        self,
        route_id: uuid.UUID,
        request: RouteStopCreateRequest,
    ) -> RouteStop:
        # Verify route exists
        route = await self.get_route_by_id(route_id)
        if not route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Route not found.",
            )

        # Verify stop exists
        stop = await self.get_stop_by_id(request.stop_id)
        if not stop:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stop not found.",
            )

        # Check for sequence conflict on this route
        result = await self.session.execute(
            select(RouteStop).where(
                RouteStop.route_id == route_id,
                RouteStop.sequence == request.sequence,
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Sequence position {request.sequence} is already occupied on this route.",
            )

        # Invariant: origin stop (sequence 1) should start at distance 0.0
        if request.sequence == 1 and request.distance_from_origin_km != 0.0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Origin stop (sequence 1) must have distance_from_origin_km = 0.0.",
            )

        route_stop = RouteStop(
            id=uuid.uuid4(),
            route_id=route_id,
            stop_id=request.stop_id,
            sequence=request.sequence,
            distance_from_origin_km=request.distance_from_origin_km,
            is_active=True,
        )
        self.session.add(route_stop)
        await self.session.commit()
        await self.session.refresh(route_stop, ["stop"])
        return route_stop

    async def list_route_stops(self, route_id: uuid.UUID) -> Sequence[RouteStop]:
        route = await self.get_route_by_id(route_id)
        if not route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Route not found.",
            )
        result = await self.session.execute(
            select(RouteStop)
            .options(selectinload(RouteStop.stop))
            .where(RouteStop.route_id == route_id)
            .order_by(RouteStop.sequence.asc())
        )
        return result.scalars().all()

    async def update_route_stop(
        self,
        route_id: uuid.UUID,
        stop_id: uuid.UUID,
        request: RouteStopUpdateRequest,
    ) -> RouteStop:
        route_stop = await self.get_route_stop(route_id, stop_id)
        if not route_stop:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stop is not part of this route.",
            )

        if request.sequence is not None and request.sequence != route_stop.sequence:
            conflict = await self.session.execute(
                select(RouteStop).where(
                    RouteStop.route_id == route_id,
                    RouteStop.sequence == request.sequence,
                    RouteStop.id != route_stop.id,
                )
            )
            if conflict.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Sequence {request.sequence} is already occupied on this route.",
                )
            route_stop.sequence = request.sequence

        if request.distance_from_origin_km is not None:
            route_stop.distance_from_origin_km = request.distance_from_origin_km

        if request.is_active is not None:
            route_stop.is_active = request.is_active

        await self.session.commit()
        await self.session.refresh(route_stop, ["stop"])
        return route_stop

    async def remove_route_stop(self, route_id: uuid.UUID, stop_id: uuid.UUID) -> None:
        route_stop = await self.get_route_stop(route_id, stop_id)
        if not route_stop:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stop is not part of this route.",
            )
        await self.session.delete(route_stop)
        await self.session.commit()

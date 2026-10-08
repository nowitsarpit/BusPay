"""
Fare Engine Service.

DOMAIN RESPONSIBILITIES:
- Authoritative backend fare calculation:
  boarding_stop + destination_stop + route + fare_configuration = fare
- Complete independence from HTTP, WebSockets, or UI components.
- Strict monetary precision:
  All monetary calculations use Python Decimal with ROUND_HALF_UP.
  Floating-point arithmetic is strictly forbidden for currency and pricing.
- Domain validation:
  Route must be ACTIVE.
  Boarding and destination stops must be ACTIVE and belong to the specified route.
  Destination stop sequence must be strictly greater than boarding stop sequence.
  Canonical distance delta is computed from RouteStop.distance_from_origin_km.
"""

from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import RouteStatus, StopStatus
from app.models.fare import FareConfiguration
from app.models.route import Route, RouteStop, Stop
from app.schemas.fare import (
    FareCalculateRequest,
    FareCalculateResponse,
    FareConfigCreateRequest,
    FareConfigUpdateRequest,
)

CURRENCY_DECIMAL_PLACES = Decimal("0.01")


def compute_fare_pure(
    distance_km: Decimal,
    base_fare: Decimal,
    base_distance_km: Decimal,
    per_km_rate: Decimal,
    minimum_fare: Decimal,
    maximum_fare: Decimal | None,
) -> tuple[Decimal, Decimal]:
    """
    Pure deterministic mathematical fare calculation function.
    Returns (calculated_fare, final_fare_clamped).
    Uses strict Decimal arithmetic with ROUND_HALF_UP.
    """
    # 1. Base distance check
    if distance_km <= base_distance_km:
        raw_fare = base_fare
    else:
        chargeable_extra_distance = distance_km - base_distance_km
        raw_fare = base_fare + (chargeable_extra_distance * per_km_rate)

    calculated_fare = raw_fare.quantize(CURRENCY_DECIMAL_PLACES, rounding=ROUND_HALF_UP)

    # 2. Minimum fare floor
    clamped_fare = max(calculated_fare, minimum_fare)

    # 3. Maximum fare ceiling
    if maximum_fare is not None:
        clamped_fare = min(clamped_fare, maximum_fare)

    final_fare = clamped_fare.quantize(CURRENCY_DECIMAL_PLACES, rounding=ROUND_HALF_UP)
    return calculated_fare, final_fare


class FareService:
    """Service handling fare configuration management and authoritative journey pricing."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Configuration Management
    # -------------------------------------------------------------------------

    async def create_configuration(self, request: FareConfigCreateRequest) -> FareConfiguration:
        """Create a new fare tariff policy."""
        # If route_id is specified, verify that the route exists
        if request.route_id is not None:
            route = await self.session.get(Route, request.route_id)
            if not route:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Target route '{request.route_id}' does not exist.",
                )

        # If marked active, deactivate any existing active config for the same scope
        if request.is_active:
            if request.route_id is not None:
                await self.session.execute(
                    update(FareConfiguration)
                    .where(FareConfiguration.route_id == request.route_id, FareConfiguration.is_active.is_(True))
                    .values(is_active=False)
                )
            else:
                await self.session.execute(
                    update(FareConfiguration)
                    .where(FareConfiguration.route_id.is_(None), FareConfiguration.is_active.is_(True))
                    .values(is_active=False)
                )

        config = FareConfiguration(
            name=request.name,
            route_id=request.route_id,
            base_fare=request.base_fare,
            base_distance_km=request.base_distance_km,
            per_km_rate=request.per_km_rate,
            minimum_fare=request.minimum_fare,
            maximum_fare=request.maximum_fare,
            currency=request.currency.upper(),
            is_active=request.is_active,
        )
        self.session.add(config)
        await self.session.commit()
        await self.session.refresh(config)
        return config

    async def get_configuration(self, config_id: uuid.UUID) -> FareConfiguration | None:
        """Retrieve a fare configuration by ID."""
        return await self.session.get(FareConfiguration, config_id)

    async def list_configurations(
        self,
        route_id: uuid.UUID | None = None,
        is_active: bool | None = None,
    ) -> Sequence[FareConfiguration]:
        """List fare configurations with optional scope filtering."""
        query = select(FareConfiguration).order_by(FareConfiguration.created_at.desc())
        if route_id is not None:
            query = query.where(FareConfiguration.route_id == route_id)
        if is_active is not None:
            query = query.where(FareConfiguration.is_active == is_active)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def activate_configuration(self, config_id: uuid.UUID) -> FareConfiguration:
        """Activate a configuration and deactivate conflicting active configs in same scope."""
        config = await self.get_configuration(config_id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Fare configuration not found.",
            )

        if config.route_id is not None:
            await self.session.execute(
                update(FareConfiguration)
                .where(FareConfiguration.route_id == config.route_id, FareConfiguration.is_active.is_(True))
                .values(is_active=False)
            )
        else:
            await self.session.execute(
                update(FareConfiguration)
                .where(FareConfiguration.route_id.is_(None), FareConfiguration.is_active.is_(True))
                .values(is_active=False)
            )

        config.is_active = True
        await self.session.commit()
        await self.session.refresh(config)
        return config

    # -------------------------------------------------------------------------
    # Authoritative Fare Calculation
    # -------------------------------------------------------------------------

    async def calculate_fare(self, request: FareCalculateRequest) -> FareCalculateResponse:
        """
        Authoritatively calculate journey fare based on route stop placements,
        canonical cumulative distances, and active fare policy.
        """
        # 1. Fetch Route with ordered stops
        route_query = (
            select(Route)
            .where(Route.id == request.route_id)
            .options(
                selectinload(Route.route_stops).selectinload(RouteStop.stop)
            )
        )
        route_res = await self.session.execute(route_query)
        route = route_res.scalar_one_or_none()
        if not route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Route '{request.route_id}' not found.",
            )

        if route.status != RouteStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Route '{route.route_number}' is currently inactive.",
            )

        # 2. Locate Boarding and Destination RouteStops
        boarding_rs: RouteStop | None = None
        destination_rs: RouteStop | None = None

        for rs in route.route_stops:
            if rs.stop_id == request.boarding_stop_id:
                boarding_rs = rs
            elif rs.stop_id == request.destination_stop_id:
                destination_rs = rs

        if boarding_rs is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Boarding stop does not belong to this route.",
            )

        if destination_rs is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Destination stop does not belong to this route.",
            )

        # Verify stop operational statuses
        if boarding_rs.stop.status != StopStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Boarding stop '{boarding_rs.stop.name}' is inactive.",
            )
        if destination_rs.stop.status != StopStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Destination stop '{destination_rs.stop.name}' is inactive.",
            )

        # 3. Direction and Sequence Validation
        if destination_rs.sequence <= boarding_rs.sequence:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Destination stop sequence ({destination_rs.sequence}) must appear strictly after "
                    f"boarding stop sequence ({boarding_rs.sequence}) along the route."
                ),
            )

        # 4. Canonical Distance Calculation
        raw_distance = destination_rs.distance_from_origin_km - boarding_rs.distance_from_origin_km
        if raw_distance < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid cumulative distances along route (destination distance < boarding distance).",
            )
        distance_km = Decimal(str(raw_distance)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 5. Resolve Fare Configuration
        fare_config: FareConfiguration | None = None

        if request.fare_config_id is not None:
            fare_config = await self.get_configuration(request.fare_config_id)
            if not fare_config or not fare_config.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Specified fare configuration '{request.fare_config_id}' is invalid or inactive.",
                )
        else:
            # First check route-specific active config
            route_cfg_query = select(FareConfiguration).where(
                FareConfiguration.route_id == route.id,
                FareConfiguration.is_active.is_(True),
            )
            route_cfg_res = await self.session.execute(route_cfg_query)
            fare_config = route_cfg_res.scalar_one_or_none()

            # If none, fallback to system-wide default active config (route_id IS NULL)
            if fare_config is None:
                default_cfg_query = select(FareConfiguration).where(
                    FareConfiguration.route_id.is_(None),
                    FareConfiguration.is_active.is_(True),
                )
                default_cfg_res = await self.session.execute(default_cfg_query)
                fare_config = default_cfg_res.scalar_one_or_none()

        if fare_config is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active fare policy found for this route or system default.",
            )

        # 6. Compute Authoritative Fare
        calculated_fare, final_fare = compute_fare_pure(
            distance_km=distance_km,
            base_fare=fare_config.base_fare,
            base_distance_km=fare_config.base_distance_km,
            per_km_rate=fare_config.per_km_rate,
            minimum_fare=fare_config.minimum_fare,
            maximum_fare=fare_config.maximum_fare,
        )

        return FareCalculateResponse(
            route_id=route.id,
            route_number=route.route_number,
            route_name=route.name,
            boarding_stop_id=boarding_rs.stop.id,
            boarding_stop_name=boarding_rs.stop.name,
            boarding_sequence=boarding_rs.sequence,
            destination_stop_id=destination_rs.stop.id,
            destination_stop_name=destination_rs.stop.name,
            destination_sequence=destination_rs.sequence,
            distance_km=distance_km,
            base_fare=fare_config.base_fare,
            calculated_fare=calculated_fare,
            final_fare=final_fare,
            currency=fare_config.currency,
            fare_config_id=fare_config.id,
            fare_config_name=fare_config.name,
        )

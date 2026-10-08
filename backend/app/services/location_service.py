"""
Location Intelligence and Telemetry Service.

DOMAIN RESPONSIBILITIES:
- Ingestion of real-time GPS telemetry from authorized conductor devices.
- Validation: coordinate boundaries, accuracy, future/stale timestamp rejection.
- Dual-layer storage:
    1. BusLocationUpdate: Immutable audit log.
    2. BusLatestLocation: Low-latency 1:1 projection for queries and dispatch.
- Geodesic Route-Matching:
    Calculates great-circle distance (Haversine formula) along the route corridor.
    Determines nearest stop, current sequence, next stop, and confidence classification:
    - HIGH: <= 100m (at/near stop)
    - MEDIUM: <= 500m (in transit corridor)
    - LOW: <= 1500m (drift / deviation)
    - OFF_ROUTE: > 1500m (out of corridor)
"""

from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.bus import Bus
from app.models.device import Device
from app.models.enums import BusStatus, DeviceStatus, TripStatus
from app.models.location import BusLatestLocation, BusLocationUpdate
from app.models.route import RouteStop
from app.models.trip import Trip
from app.schemas.location import (
    LocationIngestRequest,
    LocationResponse,
    RoutePositionResponse,
)

logger = logging.getLogger("app.location")


def calculate_haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Computes the great-circle distance between two geographic coordinates in meters
    using the Haversine formula.
    """
    R = 6371000.0  # Earth's mean radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


class LocationService:
    @staticmethod
    async def ingest_location(
        session: AsyncSession,
        device_identifier: str,
        payload: LocationIngestRequest,
    ) -> LocationResponse:
        """
        Validate device authority and ingest GPS telemetry.
        Persists an immutable historical audit record and upserts the latest position.
        """
        # 1. Authorize Device
        dev_stmt = select(Device).where(Device.device_identifier == device_identifier)
        dev_res = await session.execute(dev_stmt)
        device = dev_res.scalar_one_or_none()

        if not device:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Device '{device_identifier}' not found",
            )
        if device.status != DeviceStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Device '{device_identifier}' is not active or operational",
            )
        if device.assigned_bus_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Device '{device_identifier}' is not assigned to any bus",
            )

        # 2. Verify Assigned Bus
        bus = await session.get(Bus, device.assigned_bus_id)
        if not bus or bus.status not in (BusStatus.ACTIVE, BusStatus.IN_SERVICE):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned bus is not in an active operational state",
            )

        # 3. Validate Telemetry Timestamp
        now_utc = datetime.now(timezone.utc)
        ts = payload.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        if ts > now_utc + timedelta(minutes=5):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Telemetry timestamp cannot be in the future",
            )
        if ts < now_utc - timedelta(hours=24):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Telemetry timestamp is older than 24 hours (stale data)",
            )

        # 4. Resolve Active Trip on Bus (if currently operating a trip)
        trip_stmt = select(Trip).where(
            Trip.bus_id == bus.id,
            Trip.status == TripStatus.ACTIVE,
        )
        trip_res = await session.execute(trip_stmt)
        active_trip = trip_res.scalar_one_or_none()
        trip_id = active_trip.id if active_trip else None

        # 5. Insert Immutable Historical Log
        log_entry = BusLocationUpdate(
            bus_id=bus.id,
            device_id=device.id,
            trip_id=trip_id,
            latitude=payload.latitude,
            longitude=payload.longitude,
            speed_kmh=payload.speed_kmh,
            heading_degrees=payload.heading_degrees,
            accuracy_meters=payload.accuracy_meters,
            timestamp=ts,
            created_at=now_utc,
        )
        session.add(log_entry)

        # 6. Upsert BusLatestLocation projection
        latest_entry = await session.get(BusLatestLocation, bus.id)
        if latest_entry:
            latest_entry.device_id = device.id
            latest_entry.trip_id = trip_id
            latest_entry.latitude = payload.latitude
            latest_entry.longitude = payload.longitude
            latest_entry.speed_kmh = payload.speed_kmh
            latest_entry.heading_degrees = payload.heading_degrees
            latest_entry.accuracy_meters = payload.accuracy_meters
            latest_entry.timestamp = ts
            latest_entry.updated_at = now_utc
        else:
            latest_entry = BusLatestLocation(
                bus_id=bus.id,
                device_id=device.id,
                trip_id=trip_id,
                latitude=payload.latitude,
                longitude=payload.longitude,
                speed_kmh=payload.speed_kmh,
                heading_degrees=payload.heading_degrees,
                accuracy_meters=payload.accuracy_meters,
                timestamp=ts,
                updated_at=now_utc,
            )
            session.add(latest_entry)

        await session.commit()
        await session.refresh(latest_entry)

        logger.info(
            "Ingested telemetry for bus %s (lat=%.5f, lon=%.5f, trip=%s)",
            bus.id,
            payload.latitude,
            payload.longitude,
            trip_id,
        )

        return LocationResponse.model_validate(latest_entry)

    @staticmethod
    async def get_latest_bus_location(
        session: AsyncSession,
        bus_id: uuid.UUID,
    ) -> LocationResponse:
        """Retrieve the latest real-time GPS location for a specific bus."""
        bus = await session.get(Bus, bus_id)
        if not bus:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Bus with ID '{bus_id}' not found",
            )

        latest = await session.get(BusLatestLocation, bus_id)
        if not latest:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No location telemetry recorded for bus '{bus_id}'",
            )

        return LocationResponse.model_validate(latest)

    @staticmethod
    async def get_trip_route_position(
        session: AsyncSession,
        trip_id: uuid.UUID,
    ) -> RoutePositionResponse:
        """
        Geodesic route-matching and stop progression intelligence for an active trip.
        Computes distance to every stop on the route to determine nearest stop,
        current corridor segment, next stop, and confidence classification.
        """
        trip = await session.get(Trip, trip_id)
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Trip with ID '{trip_id}' not found",
            )

        # Get latest telemetry for the bus assigned to this trip
        latest = await session.get(BusLatestLocation, trip.bus_id)
        if not latest:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No location telemetry available for bus '{trip.bus_id}' on trip '{trip_id}'",
            )

        # Fetch route stops in sequence with stop coordinates
        stops_stmt = (
            select(RouteStop)
            .where(RouteStop.route_id == trip.route_id)
            .order_by(RouteStop.sequence)
            .options(selectinload(RouteStop.stop))
        )
        stops_res = await session.execute(stops_stmt)
        route_stops = list(stops_res.scalars().all())

        if not route_stops:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Route '{trip.route_id}' has no configured stops",
            )

        # Calculate Haversine distance to each stop along the route
        distances: list[tuple[RouteStop, float]] = []
        for rs in route_stops:
            d_meters = calculate_haversine_meters(
                latest.latitude,
                latest.longitude,
                rs.stop.latitude,
                rs.stop.longitude,
            )
            distances.append((rs, d_meters))

        # Identify nearest stop
        nearest_rs, min_dist = min(distances, key=lambda item: item[1])
        nearest_idx = route_stops.index(nearest_rs)

        # Determine next stop in route sequence
        if nearest_idx + 1 < len(route_stops):
            next_rs = route_stops[nearest_idx + 1]
            next_stop_id = next_rs.stop_id
            next_stop_name = next_rs.stop.name
        else:
            # Terminal stop reached
            next_stop_id = None
            next_stop_name = None

        # Classify confidence based on distance to nearest stop corridor
        if min_dist <= 100.0:
            confidence = "HIGH"
        elif min_dist <= 500.0:
            confidence = "MEDIUM"
        elif min_dist <= 1500.0:
            confidence = "LOW"
        else:
            confidence = "OFF_ROUTE"

        return RoutePositionResponse(
            bus_id=trip.bus_id,
            trip_id=trip.id,
            route_id=trip.route_id,
            latitude=latest.latitude,
            longitude=latest.longitude,
            speed_kmh=latest.speed_kmh,
            heading_degrees=latest.heading_degrees,
            nearest_stop_id=nearest_rs.stop_id,
            nearest_stop_name=nearest_rs.stop.name,
            nearest_stop_distance_meters=round(min_dist, 1),
            current_stop_sequence=nearest_rs.sequence,
            next_stop_id=next_stop_id,
            next_stop_name=next_stop_name,
            confidence=confidence,
            timestamp=latest.timestamp,
        )

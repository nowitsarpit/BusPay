"""
Real-Time Conductor Synchronization API & WebSocket Endpoints.

AUTHENTICATION & DEVICE AUTHORIZATION:
- WebSocket /ws/conductor/{device_identifier}:
  Validates conductor JWT token and verifies that the physical device is ACTIVE,
  assigned to a bus, and that the bus is operating an ACTIVE trip.
- Scoped Event Delivery:
  Tickets are streamed in real time strictly to the authorized vehicle's conductor terminal.
- Reconnect Recovery:
  GET /sync/trips/{trip_id}/tickets recovers the authoritative ticket state from the database.
- Performance Measurement:
  Inbound WebSocket acknowledgements track synchronization latency (ms) for KSCST benchmarks.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Annotated, Sequence

import jwt
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.dependencies import get_current_user, require_roles
from app.core.config import get_settings
from app.core.database import get_db_session
from app.models.device import Device
from app.models.enums import DeviceStatus, TicketStatus, TripStatus, UserRole
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.models.user import User
from app.schemas.sync import SyncAckMessage, SyncLatencyReport, SyncTicketEvent
from app.services.conductor_sync_manager import get_sync_manager

logger = logging.getLogger("app.sync")
router = APIRouter(prefix="/sync", tags=["Real-Time Synchronization"])


@router.websocket("/ws/conductor/{device_identifier}")
async def conductor_websocket_endpoint(
    websocket: WebSocket,
    device_identifier: str,
    token: str = Query(..., description="Conductor JWT access token"),
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> None:
    """
    Authenticated real-time WebSocket connection for conductor terminals.
    Verifies token, device assignment, and active trip status before accepting.
    """
    settings = get_settings()

    # 1. Authenticate JWT token
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id_str = payload.get("sub")
        role = payload.get("role")
        if not user_id_str or role not in {UserRole.CONDUCTOR.value, UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value}:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized role")
            return
        conductor_id = uuid.UUID(user_id_str)
    except Exception as exc:
        logger.warning("WebSocket authentication failed: %s", exc)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    # 2. Database validation of Device, Bus, and Active Trip
    # Check User
    user = await session.get(User, conductor_id)
    if not user or user.status.value != "ACTIVE":
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Inactive user")
        return

    # Check Device
    dev_query = select(Device).where(Device.device_identifier == device_identifier)
    dev_res = await session.execute(dev_query)
    device = dev_res.scalar_one_or_none()
    if not device:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Device not found")
        return

    if device.status != DeviceStatus.ACTIVE:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Device is not active")
        return

    if device.assigned_bus_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Device is not assigned to any bus")
        return

    # Check Active Trip on the assigned bus
    trip_query = select(Trip).where(
        Trip.bus_id == device.assigned_bus_id,
        Trip.status == TripStatus.ACTIVE,
    )
    trip_res = await session.execute(trip_query)
    active_trip = trip_res.scalar_one_or_none()
    if not active_trip:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="No active trip on assigned bus")
        return

    target_trip_id = active_trip.id
    target_device_id = device.id

    # 3. Accept connection and register in Sync Manager
    await websocket.accept()
    sync_mgr = get_sync_manager()
    await sync_mgr.register(target_trip_id, target_device_id, websocket)

    # Send initial connection acknowledgment
    await websocket.send_text(
        json.dumps({
            "event_type": "CONNECTION_ESTABLISHED",
            "trip_id": str(target_trip_id),
            "device_id": str(target_device_id),
            "message": "Authorized conductor real-time ticket channel active.",
        })
    )

    # 4. Message loop: handle acknowledgements and pings
    try:
        while True:
            raw_msg = await websocket.receive_text()
            try:
                data = json.loads(raw_msg)
                action = data.get("action")
                if action == "ack":
                    event_id = data.get("event_id")
                    rx_time_str = data.get("client_received_at")
                    rx_time = (
                        datetime.fromisoformat(rx_time_str)
                        if rx_time_str
                        else datetime.now(timezone.utc)
                    )
                    report = sync_mgr.record_acknowledgement(event_id, rx_time)
                    if report:
                        await websocket.send_text(
                            json.dumps({
                                "status": "ack_recorded",
                                "event_id": event_id,
                                "latency_ms": report.latency_ms,
                            })
                        )
                elif action == "ping":
                    await websocket.send_text(json.dumps({"status": "pong"}))
            except Exception as parse_err:
                logger.warning("Error processing conductor message: %s", parse_err)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for trip %s", target_trip_id)
    finally:
        await sync_mgr.unregister(target_trip_id, websocket)


@router.get(
    "/trips/{trip_id}/tickets",
    response_model=list[SyncTicketEvent],
    summary="Recover authoritative active tickets for a trip",
    dependencies=[Depends(require_roles(UserRole.CONDUCTOR, UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def recover_trip_tickets(
    trip_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Sequence[SyncTicketEvent]:
    """
    State recovery endpoint for conductor terminals upon reconnection.
    Fetches all issued and boarded tickets for the active trip from the database.
    """
    trip = await session.get(Trip, trip_id)
    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' not found.",
        )

    query = (
        select(Ticket)
        .where(
            Ticket.trip_id == trip_id,
            Ticket.status.in_([TicketStatus.ISSUED, TicketStatus.BOARDED, TicketStatus.COMPLETED]),
        )
        .order_by(Ticket.issued_at.asc().nulls_last(), Ticket.created_at.asc())
    )
    res = await session.execute(query)
    tickets = res.scalars().all()

    events: list[SyncTicketEvent] = []
    for seq, t in enumerate(tickets, start=1):
        issued_at = t.issued_at or t.created_at
        if issued_at.tzinfo is None:
            issued_at = issued_at.replace(tzinfo=timezone.utc)

        events.append(
            SyncTicketEvent(
                event_id=str(uuid.uuid4()),
                event_type="TICKET_ISSUED",
                server_sequence=seq,
                ticket_number=t.ticket_number,
                trip_id=trip.id,
                bus_id=trip.bus_id,
                route_number=t.route_number_snapshot,
                boarding_stop_name=t.boarding_stop_name_snapshot,
                destination_stop_name=t.destination_stop_name_snapshot,
                passenger_count=t.passenger_count,
                total_fare=t.total_fare,
                currency=t.currency,
                status=t.status.value,
                transaction_reference=None,
                issued_at=issued_at,
            )
        )
    return events


@router.get(
    "/metrics/latency",
    response_model=list[SyncLatencyReport],
    summary="Retrieve recorded synchronization latency benchmark metrics",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def get_sync_latency_metrics() -> Sequence[SyncLatencyReport]:
    """Retrieve recorded latency reports for performance benchmarking."""
    sync_mgr = get_sync_manager()
    return sync_mgr.get_latency_reports()

"""
Conductor Real-Time Synchronization Manager.

DOMAIN RESPONSIBILITIES:
- Scoped WebSocket routing:
  Delivers tickets strictly to conductors authorized for the matching operational Trip:
  Device -> Bus -> Active Trip -> Tickets.
  Does NOT broadcast system-wide tickets across all buses.
- Monotonic sequence ordering:
  Guarantees consistent ordering so conductor devices never display outdated states.
- Performance Measurement:
  Calculates synchronization latency (issued_at -> conductor_receipt_at) in milliseconds
  to support project performance benchmarks.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import WebSocket

from app.models.ticket import Ticket
from app.schemas.sync import SyncLatencyReport, SyncTicketEvent

logger = logging.getLogger("app.sync")


class ConductorSyncManager:
    """Singleton manager maintaining active conductor WebSocket connections and event streams."""

    def __init__(self) -> None:
        # trip_id -> dict of websocket to device_id
        self._active_connections: dict[uuid.UUID, dict[WebSocket, uuid.UUID]] = {}
        # trip_id -> current monotonic event sequence
        self._sequence_counters: dict[uuid.UUID, int] = {}
        # event_id -> (ticket_number, issued_at)
        self._dispatched_events: dict[str, tuple[str, datetime]] = {}
        # Latency benchmark records
        self._latency_reports: list[SyncLatencyReport] = []
        self._lock = asyncio.Lock()

    async def register(
        self,
        trip_id: uuid.UUID,
        device_id: uuid.UUID,
        websocket: WebSocket,
    ) -> None:
        """Register an authorized conductor terminal WebSocket connection for a trip."""
        async with self._lock:
            if trip_id not in self._active_connections:
                self._active_connections[trip_id] = {}
                self._sequence_counters[trip_id] = 0
            self._active_connections[trip_id][websocket] = device_id
            logger.info("Conductor device %s connected for trip %s", device_id, trip_id)

    async def unregister(
        self,
        trip_id: uuid.UUID,
        websocket: WebSocket,
    ) -> None:
        """Remove a conductor connection upon disconnect."""
        async with self._lock:
            if trip_id in self._active_connections:
                self._active_connections[trip_id].pop(websocket, None)
                if not self._active_connections[trip_id]:
                    del self._active_connections[trip_id]
            logger.info("Conductor connection closed for trip %s", trip_id)

    async def broadcast_ticket_event(
        self,
        trip_id: uuid.UUID,
        bus_id: uuid.UUID,
        ticket: Ticket,
        transaction_reference: str | None = None,
    ) -> SyncTicketEvent:
        """
        Deliver an authoritative TICKET_ISSUED event to conductors assigned to the trip.
        Thread-safe and order-preserving.
        """
        async with self._lock:
            current_seq = self._sequence_counters.get(trip_id, 0) + 1
            self._sequence_counters[trip_id] = current_seq

            issued_at = ticket.issued_at or datetime.now(timezone.utc)
            if issued_at.tzinfo is None:
                issued_at = issued_at.replace(tzinfo=timezone.utc)

            event = SyncTicketEvent(
                event_id=str(uuid.uuid4()),
                event_type="TICKET_ISSUED",
                server_sequence=current_seq,
                ticket_number=ticket.ticket_number,
                trip_id=trip_id,
                bus_id=bus_id,
                route_number=ticket.route_number_snapshot,
                boarding_stop_name=ticket.boarding_stop_name_snapshot,
                destination_stop_name=ticket.destination_stop_name_snapshot,
                passenger_count=ticket.passenger_count,
                total_fare=ticket.total_fare,
                currency=ticket.currency,
                status=ticket.status.value,
                transaction_reference=transaction_reference,
                issued_at=issued_at,
            )

            self._dispatched_events[event.event_id] = (ticket.ticket_number, issued_at)

            # Get target connections for this specific trip
            target_sockets = list(self._active_connections.get(trip_id, {}).keys())

        # Send JSON payload across target connections
        payload_text = event.model_dump_json()
        dead_sockets: list[WebSocket] = []

        for ws in target_sockets:
            try:
                await ws.send_text(payload_text)
            except Exception as exc:
                logger.warning("Failed sending event to conductor socket: %s", exc)
                dead_sockets.append(ws)

        if dead_sockets:
            async with self._lock:
                for ws in dead_sockets:
                    if trip_id in self._active_connections:
                        self._active_connections[trip_id].pop(ws, None)

        return event

    def record_acknowledgement(
        self,
        event_id: str,
        client_received_at: datetime,
    ) -> SyncLatencyReport | None:
        """
        Record client event acknowledgement and compute transit synchronization latency.
        """
        event_data = self._dispatched_events.get(event_id)
        if not event_data:
            return None

        ticket_number, issued_at = event_data
        if client_received_at.tzinfo is None:
            client_received_at = client_received_at.replace(tzinfo=timezone.utc)

        delta = (client_received_at - issued_at).total_seconds()
        latency_ms = max(0.0, round(delta * 1000, 2))

        report = SyncLatencyReport(
            event_id=event_id,
            ticket_number=ticket_number,
            issued_at=issued_at,
            client_received_at=client_received_at,
            latency_ms=latency_ms,
        )
        self._latency_reports.append(report)
        return report

    def get_latency_reports(self) -> list[SyncLatencyReport]:
        """Retrieve recorded latency reports."""
        return list(self._latency_reports)

    def get_active_connection_count(self, trip_id: uuid.UUID | None = None) -> int:
        """Return count of active connections for a trip or globally."""
        if trip_id is not None:
            return len(self._active_connections.get(trip_id, {}))
        return sum(len(conns) for conns in self._active_connections.values())


# Singleton instance
_sync_manager = ConductorSyncManager()


def get_sync_manager() -> ConductorSyncManager:
    """Access the global ConductorSyncManager singleton."""
    return _sync_manager

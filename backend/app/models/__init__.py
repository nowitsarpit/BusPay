"""
Domain ORM models package.

All models must be imported here so that Alembic's target_metadata can discover
every table schema automatically.
"""

from __future__ import annotations

from app.models.bus import Bus, BusQRCode
from app.models.device import Device
from app.models.enums import (
    BusStatus,
    DeviceStatus,
    RouteStatus,
    StopStatus,
    TicketStatus,
    TripStatus,
    PaymentStatus,
    UserRole,
    UserStatus,
)
from app.models.fare import FareConfiguration
from app.models.location import BusLatestLocation, BusLocationUpdate
from app.models.payment import Payment, PaymentWebhookEvent
from app.models.refresh_token import RefreshTokenSession
from app.models.route import Route, RouteStop, Stop
from app.models.ticket import InvalidTicketStateTransitionError, Ticket, TicketPassenger
from app.models.trip import Trip
from app.models.user import User

__all__ = [
    "UserRole",
    "UserStatus",
    "BusStatus",
    "DeviceStatus",
    "RouteStatus",
    "StopStatus",
    "TripStatus",
    "TicketStatus",
    "PaymentStatus",
    "User",
    "RefreshTokenSession",
    "Bus",
    "BusQRCode",
    "Device",
    "Route",
    "Stop",
    "RouteStop",
    "Trip",
    "FareConfiguration",
    "Ticket",
    "TicketPassenger",
    "InvalidTicketStateTransitionError",
    "Payment",
    "PaymentWebhookEvent",
    "BusLocationUpdate",
    "BusLatestLocation",
]




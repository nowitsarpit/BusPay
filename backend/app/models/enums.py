"""
Domain enumerations for the BusPay system.

Enums define controlled, typed states across the domain model rather than
relying on arbitrary strings.
"""

from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    """User authorization roles."""
    PASSENGER = "PASSENGER"
    CONDUCTOR = "CONDUCTOR"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"


class UserStatus(str, enum.Enum):
    """Lifecycle and operational state of a user account."""
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DEACTIVATED = "DEACTIVATED"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"


class BusStatus(str, enum.Enum):
    """Controlled operational states for a physical bus."""
    ACTIVE = "ACTIVE"
    IN_SERVICE = "IN_SERVICE"
    MAINTENANCE = "MAINTENANCE"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"


class DeviceStatus(str, enum.Enum):
    """Controlled operational states for a conductor-side mobile/POS device."""
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class RouteStatus(str, enum.Enum):
    """Operational status of a transit route."""
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class StopStatus(str, enum.Enum):
    """Operational status of a physical transport stop."""
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class TripStatus(str, enum.Enum):
    """Lifecycle state of an operational transit trip."""
    SCHEDULED = "SCHEDULED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class TicketStatus(str, enum.Enum):
    """
    Controlled lifecycle state machine for a transit passenger ticket.
    Transitions must follow explicit business rules; direct arbitrary modifications are forbidden.
    """
    CREATED = "CREATED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PAYMENT_VERIFICATION = "PAYMENT_VERIFICATION"
    PAID = "PAID"
    ISSUED = "ISSUED"
    BOARDED = "BOARDED"
    COMPLETED = "COMPLETED"

    # Terminal / Failure states
    PAYMENT_FAILED = "PAYMENT_FAILED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class PaymentStatus(str, enum.Enum):
    """
    Controlled internal lifecycle state for a digital payment transaction.
    Maps provider-specific states into a unified internal model.
    """
    CREATED = "CREATED"
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    REFUNDED = "REFUNDED"



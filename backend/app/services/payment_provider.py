"""
Payment Provider Abstraction and Implementation.

Provides a clean boundary between the BusPay ticketing/payment domain
and external payment gateways (UPI, Razorpay, Mock Sandbox, etc.).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.core.config import get_settings


@dataclass(frozen=True)
class ProviderOrderResult:
    """Outcome of creating an external payment order."""

    provider: str
    provider_order_id: str
    amount: Decimal
    currency: str
    checkout_params: dict[str, Any]


@dataclass(frozen=True)
class ProviderWebhookPayload:
    """Standardized provider webhook verification payload."""

    event_id: str
    event_type: str
    provider_order_id: str
    provider_payment_id: str
    amount: Decimal
    currency: str
    status: str  # "success" / "failed"
    failure_reason: str | None = None


class PaymentProvider(ABC):
    """Abstract interface defining the payment provider contract."""

    @abstractmethod
    def create_order(
        self,
        amount: Decimal,
        currency: str,
        receipt_id: str,
    ) -> ProviderOrderResult:
        """Create an order on the payment gateway."""
        ...

    @abstractmethod
    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        """Verify the cryptographic signature of an inbound webhook payload."""
        ...

    @abstractmethod
    def parse_webhook_event(
        self,
        payload_bytes: bytes,
    ) -> ProviderWebhookPayload:
        """Parse raw webhook bytes into a standardized event payload."""
        ...


class MockUpiPaymentProvider(PaymentProvider):
    """
    Production-quality mock / test payment provider for UPI and digital card payments.
    Uses standard HMAC-SHA256 signature verification.
    """

    def __init__(self, webhook_secret: str | None = None) -> None:
        self.webhook_secret = webhook_secret or get_settings().PAYMENT_WEBHOOK_SECRET

    @staticmethod
    def compute_signature(payload_bytes: bytes, secret: str) -> str:
        """Compute HMAC-SHA256 signature for payload verification and testing."""
        return hmac.new(
            secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()

    def create_order(
        self,
        amount: Decimal,
        currency: str,
        receipt_id: str,
    ) -> ProviderOrderResult:
        order_token = secrets.token_hex(8)
        order_id = f"order_{order_token}"
        return ProviderOrderResult(
            provider="mock_upi",
            provider_order_id=order_id,
            amount=amount,
            currency=currency,
            checkout_params={
                "provider": "mock_upi",
                "order_id": order_id,
                "amount": str(amount),
                "currency": currency,
                "receipt_id": receipt_id,
                "upi_vpa": "buspay.transit@bank",
            },
        )

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        if not signature_header:
            return False
        expected_sig = self.compute_signature(payload_bytes, self.webhook_secret)
        return hmac.compare_digest(expected_sig, signature_header)

    def parse_webhook_event(
        self,
        payload_bytes: bytes,
    ) -> ProviderWebhookPayload:
        data = json.loads(payload_bytes.decode("utf-8"))
        # Standardized schema expectations
        return ProviderWebhookPayload(
            event_id=data.get("event_id", f"evt_{secrets.token_hex(6)}"),
            event_type=data.get("event_type", "payment.captured"),
            provider_order_id=data["provider_order_id"],
            provider_payment_id=data.get("provider_payment_id", f"pay_{secrets.token_hex(8)}"),
            amount=Decimal(str(data["amount"])),
            currency=data.get("currency", "INR").upper(),
            status=data.get("status", "success"),
            failure_reason=data.get("failure_reason"),
        )


def get_payment_provider() -> PaymentProvider:
    """Factory providing the configured payment provider."""
    settings = get_settings()
    # Can easily support other gateways (e.g. Razorpay, Stripe) based on settings.PAYMENT_PROVIDER
    return MockUpiPaymentProvider(webhook_secret=settings.PAYMENT_WEBHOOK_SECRET)

"""
Fare Engine Pydantic schemas.

Monetary fields are typed as Decimal to ensure zero floating-point precision loss.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FareConfigCreateRequest(BaseModel):
    """Schema for creating a data-driven fare configuration."""

    name: str = Field(..., min_length=2, max_length=100, description="Configuration identifier name")
    route_id: uuid.UUID | None = Field(None, description="Optional route override; null for system default")
    base_fare: Decimal = Field(..., ge=0, description="Base starting fare")
    base_distance_km: Decimal = Field(..., ge=0, description="Distance included in base fare in km")
    per_km_rate: Decimal = Field(..., ge=0, description="Additional charge per km beyond base distance")
    minimum_fare: Decimal = Field(..., ge=0, description="Minimum payable fare floor")
    maximum_fare: Decimal | None = Field(None, ge=0, description="Optional maximum payable fare ceiling")
    currency: str = Field("INR", min_length=3, max_length=3, description="ISO 4217 currency code")
    is_active: bool = Field(True, description="Whether this tariff is active")

    @model_validator(mode="after")
    def validate_min_max_fare(self) -> FareConfigCreateRequest:
        if self.maximum_fare is not None and self.maximum_fare < self.minimum_fare:
            raise ValueError("maximum_fare cannot be less than minimum_fare")
        return self


class FareConfigUpdateRequest(BaseModel):
    """Schema for updating an existing fare configuration."""

    name: str | None = Field(None, min_length=2, max_length=100)
    base_fare: Decimal | None = Field(None, ge=0)
    base_distance_km: Decimal | None = Field(None, ge=0)
    per_km_rate: Decimal | None = Field(None, ge=0)
    minimum_fare: Decimal | None = Field(None, ge=0)
    maximum_fare: Decimal | None = Field(None, ge=0)
    currency: str | None = Field(None, min_length=3, max_length=3)
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_min_max(self) -> FareConfigUpdateRequest:
        if self.minimum_fare is not None and self.maximum_fare is not None:
            if self.maximum_fare < self.minimum_fare:
                raise ValueError("maximum_fare cannot be less than minimum_fare")
        return self


class FareConfigResponse(BaseModel):
    """Authoritative fare configuration details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    route_id: uuid.UUID | None
    base_fare: Decimal
    base_distance_km: Decimal
    per_km_rate: Decimal
    minimum_fare: Decimal
    maximum_fare: Decimal | None
    currency: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class FareCalculateRequest(BaseModel):
    """
    Request payload for authoritative backend fare calculation.
    Never accepts client-submitted price.
    """

    route_id: uuid.UUID = Field(..., description="Route on which the journey takes place")
    boarding_stop_id: uuid.UUID = Field(..., description="Origin / boarding stop identifier")
    destination_stop_id: uuid.UUID = Field(..., description="Destination / alighting stop identifier")
    fare_config_id: uuid.UUID | None = Field(None, description="Optional explicit tariff policy ID")
    trip_id: uuid.UUID | None = Field(None, description="Optional active operational trip context")

    @model_validator(mode="after")
    def validate_different_stops(self) -> FareCalculateRequest:
        if self.boarding_stop_id == self.destination_stop_id:
            raise ValueError("Boarding stop and destination stop cannot be the same.")
        return self


class FareCalculateResponse(BaseModel):
    """
    Authoritative backend-calculated fare response.
    Fully explains route, distance, applied rate, and final clamped payable amount.
    """

    model_config = ConfigDict(from_attributes=True)

    route_id: uuid.UUID
    route_number: str
    route_name: str
    boarding_stop_id: uuid.UUID
    boarding_stop_name: str
    boarding_sequence: int
    destination_stop_id: uuid.UUID
    destination_stop_name: str
    destination_sequence: int
    distance_km: Decimal
    base_fare: Decimal
    calculated_fare: Decimal
    final_fare: Decimal
    currency: str
    fare_config_id: uuid.UUID
    fare_config_name: str

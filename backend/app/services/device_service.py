"""
Device service: encapsulates conductor device registration, lifecycle, assignment, and revocation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.models.enums import DeviceStatus
from app.schemas.device import DeviceCreateRequest
from app.services.bus_service import BusService


class DeviceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.bus_service = BusService(session)

    async def get_by_id(self, device_id: uuid.UUID) -> Device | None:
        result = await self.session.execute(
            select(Device).where(Device.id == device_id)
        )
        return result.scalar_one_or_none()

    async def get_by_identifier(self, device_identifier: str) -> Device | None:
        result = await self.session.execute(
            select(Device).where(Device.device_identifier == device_identifier.strip())
        )
        return result.scalar_one_or_none()

    async def register_device(self, request: DeviceCreateRequest) -> Device:
        clean_identifier = request.device_identifier.strip()
        existing = await self.get_by_identifier(clean_identifier)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Device with identifier '{clean_identifier}' is already registered.",
            )

        device = Device(
            id=uuid.uuid4(),
            device_identifier=clean_identifier,
            name=request.name.strip(),
            model=request.model.strip() if request.model else None,
            status=DeviceStatus.PENDING,
            registered_at=datetime.now(timezone.utc),
        )
        self.session.add(device)
        await self.session.commit()
        await self.session.refresh(device)
        return device

    async def list_devices(
        self,
        status_filter: DeviceStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Device]:
        query = select(Device).order_by(Device.registered_at.desc())
        if status_filter:
            query = query.where(Device.status == status_filter)
        result = await self.session.execute(query.offset(offset).limit(limit))
        return result.scalars().all()

    async def assign_device(self, device: Device, bus_id: uuid.UUID | None) -> Device:
        """Assign or unassign a device to/from a bus."""
        if device.status == DeviceStatus.REVOKED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot assign a revoked device. Re-registration is required.",
            )

        if bus_id is not None:
            bus = await self.bus_service.get_by_id(bus_id)
            if not bus:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Specified bus was not found.",
                )
            device.assigned_bus_id = bus.id
            device.assigned_at = datetime.now(timezone.utc)
            # Activate device on assignment if pending
            if device.status == DeviceStatus.PENDING:
                device.status = DeviceStatus.ACTIVE
        else:
            device.assigned_bus_id = None
            device.assigned_at = None

        await self.session.commit()
        await self.session.refresh(device)
        return device

    async def update_status(self, device: Device, new_status: DeviceStatus) -> Device:
        device.status = new_status
        if new_status == DeviceStatus.REVOKED:
            device.revoked_at = datetime.now(timezone.utc)
            device.assigned_bus_id = None  # Revoked devices must be detached from bus
            device.assigned_at = None

        await self.session.commit()
        await self.session.refresh(device)
        return device

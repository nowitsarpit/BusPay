"""
Bus service: encapsulates business invariants for physical buses and their static QR identities.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.bus import Bus, BusQRCode
from app.models.enums import BusStatus
from app.schemas.bus import BusCreateRequest, BusUpdateRequest


class BusService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, bus_id: uuid.UUID) -> Bus | None:
        result = await self.session.execute(
            select(Bus).options(selectinload(Bus.qr_code)).where(Bus.id == bus_id)
        )
        return result.scalar_one_or_none()

    async def get_by_fleet_number(self, fleet_number: str) -> Bus | None:
        result = await self.session.execute(
            select(Bus).where(Bus.fleet_number == fleet_number.strip().upper())
        )
        return result.scalar_one_or_none()

    async def get_by_registration_number(self, registration_number: str) -> Bus | None:
        result = await self.session.execute(
            select(Bus).where(Bus.registration_number == registration_number.strip().upper())
        )
        return result.scalar_one_or_none()

    async def get_by_qr_code(self, qr_code_str: str) -> Bus | None:
        """
        Resolve a physical bus from its static QR code token.
        Important domain rule: QR identifies the physical bus, NOT a route or trip.
        """
        result = await self.session.execute(
            select(Bus)
            .join(BusQRCode)
            .options(selectinload(Bus.qr_code))
            .where(BusQRCode.code == qr_code_str, BusQRCode.is_active == True)  # noqa: E712
        )
        return result.scalar_one_or_none()

    async def create_bus(self, request: BusCreateRequest) -> Bus:
        fleet_no = request.fleet_number.strip().upper()
        reg_no = request.registration_number.strip().upper()

        # Check unique fleet identifier
        if await self.get_by_fleet_number(fleet_no):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Bus with fleet number '{fleet_no}' already exists.",
            )

        # Check unique registration number
        if await self.get_by_registration_number(reg_no):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Bus with registration number '{reg_no}' already exists.",
            )

        bus_id = uuid.uuid4()
        bus = Bus(
            id=bus_id,
            fleet_number=fleet_no,
            registration_number=reg_no,
            status=BusStatus.ACTIVE,
            capacity=request.capacity,
            model=request.model.strip() if request.model else None,
        )
        self.session.add(bus)

        # Create physical/static QR identity for this bus
        qr_code = BusQRCode(
            id=uuid.uuid4(),
            bus_id=bus_id,
            code=f"BPQ-{secrets.token_urlsafe(24)}",
            is_active=True,
        )
        self.session.add(qr_code)

        await self.session.commit()
        await self.session.refresh(bus, ["qr_code"])
        return bus

    async def list_buses(
        self,
        status_filter: BusStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Bus]:
        query = select(Bus).options(selectinload(Bus.qr_code)).order_by(Bus.created_at.desc())
        if status_filter:
            query = query.where(Bus.status == status_filter)
        result = await self.session.execute(query.offset(offset).limit(limit))
        return result.scalars().all()

    async def update_bus(self, bus: Bus, request: BusUpdateRequest) -> Bus:
        if request.fleet_number is not None:
            fleet_no = request.fleet_number.strip().upper()
            if fleet_no != bus.fleet_number:
                existing = await self.get_by_fleet_number(fleet_no)
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Fleet number '{fleet_no}' is already in use.",
                    )
                bus.fleet_number = fleet_no

        if request.registration_number is not None:
            reg_no = request.registration_number.strip().upper()
            if reg_no != bus.registration_number:
                existing = await self.get_by_registration_number(reg_no)
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Registration number '{reg_no}' is already in use.",
                    )
                bus.registration_number = reg_no

        if request.capacity is not None:
            bus.capacity = request.capacity

        if request.model is not None:
            bus.model = request.model.strip()

        await self.session.commit()
        await self.session.refresh(bus, ["qr_code"])
        return bus

    async def update_status(self, bus: Bus, new_status: BusStatus) -> Bus:
        bus.status = new_status
        await self.session.commit()
        await self.session.refresh(bus, ["qr_code"])
        return bus

    async def regenerate_qr_code(self, bus: Bus) -> BusQRCode:
        """
        Regenerate the static physical QR code for a bus (e.g. if damaged or replaced).
        Deactivates existing code and assigns a new immutable token.
        """
        if bus.qr_code:
            bus.qr_code.is_active = False
            await self.session.delete(bus.qr_code)
            await self.session.flush()

        new_qr = BusQRCode(
            id=uuid.uuid4(),
            bus_id=bus.id,
            code=f"BPQ-{secrets.token_urlsafe(24)}",
            is_active=True,
        )
        self.session.add(new_qr)
        await self.session.commit()
        await self.session.refresh(new_qr)
        return new_qr

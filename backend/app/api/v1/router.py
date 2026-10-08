"""
API v1 root router.

All v1 endpoint routers are registered here.  The main application mounts
this router under the v1 prefix defined in Settings.API_V1_PREFIX.

Registering routers here (rather than in main.py) keeps main.py focused
on application wiring and makes it easy to add new endpoint groups in
future sprints without touching the main module.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    buses,
    devices,
    fares,
    health,
    location,
    payments,
    routes,
    stops,
    sync,
    tickets,
    trips,
    users,
    research,
)

router = APIRouter()

router.include_router(health.router)
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(buses.router)
router.include_router(devices.router)
router.include_router(routes.router)
router.include_router(stops.router)
router.include_router(trips.router)
router.include_router(fares.router)
router.include_router(tickets.router)
router.include_router(payments.router)
router.include_router(sync.router)
router.include_router(location.router)
router.include_router(research.router)





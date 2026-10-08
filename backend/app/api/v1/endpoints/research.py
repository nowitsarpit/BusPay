"""
Research Evaluation API Endpoints for KSCST Transit Innovation Benchmark.

Endpoints:
- GET /api/v1/research/benchmark-comparison:
  Retrieves comparative evaluation metrics (Conventional vs BusPay).
- POST /api/v1/research/simulation/run:
  Executes simulated transit corridor load scenario comparing throughput and latency.
"""

from __future__ import annotations

from typing import Annotated
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.v1.dependencies import require_roles
from app.models.enums import UserRole
from app.services.conductor_sync_manager import get_sync_manager
from app.services.research_metrics_service import (
    ResearchMetricsService,
    SimulationResult,
    SystemPerformanceComparison,
    get_research_service,
)

router = APIRouter(prefix="/research", tags=["Research & Evaluation"])


class RunSimulationRequest(BaseModel):
    passenger_volume: int = Field(default=50, ge=1, le=1000, description="Number of boarding passengers to model")


@router.get(
    "/benchmark-comparison",
    response_model=SystemPerformanceComparison,
    summary="Retrieve empirical transit benchmark metrics comparing Conventional vs BusPay",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def get_benchmark_comparison(
    research_svc: Annotated[ResearchMetricsService, Depends(get_research_service)],
) -> SystemPerformanceComparison:
    """
    Returns empirical performance metrics demonstrating BusPay speedups,
    evasion mitigation, and conductor sync latency compliance (<100ms).
    """
    sync_mgr = get_sync_manager()
    reports = sync_mgr.get_latency_reports()

    comp = SystemPerformanceComparison()
    if reports:
        avg_lat = round(sum(r.latency_ms for r in reports) / len(reports), 2)
        comp.achieved_avg_sync_latency_ms = avg_lat
        comp.target_sla_met = avg_lat <= comp.sync_latency_target_ms

    return comp


@router.post(
    "/simulation/run",
    response_model=SimulationResult,
    summary="Simulate corridor boarding throughput and sync distribution",
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.SUPER_ADMIN))],
)
async def run_corridor_simulation(
    req: RunSimulationRequest,
    research_svc: Annotated[ResearchMetricsService, Depends(get_research_service)],
) -> SimulationResult:
    """
    Run simulated transit corridor load and calculate time savings,
    speedup factors, and sync latency percentile distribution.
    """
    sync_mgr = get_sync_manager()
    reports = sync_mgr.get_latency_reports()
    latencies = [float(r.latency_ms) for r in reports] if reports else None

    return research_svc.run_corridor_simulation(
        passenger_volume=req.passenger_volume,
        empirical_latencies=latencies,
    )

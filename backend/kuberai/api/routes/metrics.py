"""Dashboard metrics: reads through the snapshot cache, never recomputes blind."""

from __future__ import annotations

from fastapi import APIRouter

from kuberai.metrics.schema import DashboardMetrics
from kuberai.metrics.snapshots import get_dashboard_metrics

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("/dashboard", response_model=DashboardMetrics)
async def dashboard() -> DashboardMetrics:
    """Everything the Home page needs in one call. `computed_at` is the oldest
    of the component snapshots — the honest "numbers as of" timestamp, not
    necessarily the time of this request."""
    return await get_dashboard_metrics()

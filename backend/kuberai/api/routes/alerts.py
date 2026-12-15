"""Compliance and anomaly alerts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from kuberai.compliance import service
from kuberai.compliance.schema import Alert, AlertSummary, ScanResult, StatusIn
from kuberai.db.engine import get_sessionmaker
from kuberai.db.models import alerts

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


async def _one(alert_id: str) -> Alert:
    async with get_sessionmaker()() as session:
        found = next((a for a in await service.list_alerts(session) if a.id == alert_id), None)
    if found is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return found


@router.get("", response_model=list[Alert])
async def get_alerts() -> list[Alert]:
    async with get_sessionmaker()() as session:
        return await service.list_alerts(session)


@router.get("/summary", response_model=AlertSummary)
async def get_summary() -> AlertSummary:
    async with get_sessionmaker()() as session:
        return await service.summary(session)


@router.post("/scan", response_model=ScanResult)
async def scan(all: bool = False) -> ScanResult:
    """Scan records not seen yet; `all=true` looks at every record again (existing alerts are kept)."""
    return ScanResult(new_alerts=await service.scan_new_records(rescan_all=all))


@router.patch("/{alert_id}", response_model=Alert)
async def patch_alert(alert_id: str, body: StatusIn) -> Alert:
    try:
        async with get_sessionmaker()() as session, session.begin():
            await service.set_status(session, alert_id, body.status)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return await _one(alert_id)


@router.post("/{alert_id}/analyze", response_model=Alert)
async def analyze(alert_id: str) -> Alert:
    async with get_sessionmaker()() as session:
        exists = (await session.execute(select(alerts.c.id).where(alerts.c.id == alert_id))).scalar()
    if exists is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    await service.start_analysis(alert_id)
    return await _one(alert_id)

"""The dashboard's agent-added widgets — the part of the dashboard that grows
on its own, separate from the fixed panels (KPIs, cashflow, spend, receivables)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kuberai.agents.panel import PanelError, make_spec
from kuberai.dashboard.queries import fetch_known_categories
from kuberai.dashboard.schema import Widget
from kuberai.dashboard.service import (
    dismiss_widget,
    list_widgets,
    pin_panel,
    preview_panel,
    suggest_from_query,
    suggest_top_uncovered,
)
from kuberai.dashboard.spec import PanelSpec, describe
from kuberai.db.engine import get_sessionmaker

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


class SuggestRequest(BaseModel):
    query: str | None = None


class SuggestResponse(BaseModel):
    widget: Widget | None
    message: str


@router.get("/widgets", response_model=list[Widget])
async def get_widgets() -> list[Widget]:
    sm = get_sessionmaker()
    async with sm() as session:
        return await list_widgets(session)


@router.delete("/widgets/{widget_id}", response_model=list[Widget])
async def delete_widget(widget_id: str) -> list[Widget]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        found = await dismiss_widget(session, widget_id)
    if not found:
        raise HTTPException(status_code=404, detail="Widget not found")
    async with sm() as session:
        return await list_widgets(session)


@router.post("/suggest", response_model=SuggestResponse)
async def suggest_widget(body: SuggestRequest) -> SuggestResponse:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        query = (body.query or "").strip()
        if query:
            widget, message = await suggest_from_query(session, query)
        else:
            widget, message = await suggest_top_uncovered(session)
    return SuggestResponse(widget=widget, message=message)


class SpinRequest(BaseModel):
    request: str = Field(min_length=1, max_length=500)
    previous: PanelSpec | None = None


class SpinResponse(BaseModel):
    message: str
    spec: PanelSpec | None = None
    data: dict | None = None


@router.post("/spin", response_model=SpinResponse)
async def spin_panel(body: SpinRequest) -> SpinResponse:
    """The Panel Spinner: build and fill a panel, without saving it."""
    sm = get_sessionmaker()
    async with sm() as session:
        categories = (await fetch_known_categories(session))[:40]
    try:
        spec = await make_spec(body.request, body.previous, categories)
    except PanelError as e:
        return SpinResponse(message=str(e))
    except Exception as e:  # model unreachable
        logger.warning("Panel Spinner model call failed", exc_info=True)
        raise HTTPException(status_code=503, detail="The model is not reachable. Is Ollama running?") from e
    async with sm() as session:
        data = await preview_panel(session, spec)
    return SpinResponse(message=describe(spec), spec=spec, data=data)


@router.post("/preview", response_model=SpinResponse)
async def preview_spec(spec: PanelSpec) -> SpinResponse:
    """Refill a panel after a chart-type switch. No model call."""
    async with get_sessionmaker()() as session:
        data = await preview_panel(session, spec)
    return SpinResponse(message=describe(spec), spec=spec, data=data)


@router.post("/widgets", response_model=list[Widget])
async def pin_widget(spec: PanelSpec) -> list[Widget]:
    """"Spin on dashboard". The spec is re-validated here; no client SQL or data is stored."""
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await pin_panel(session, spec)
    async with sm() as session:
        return await list_widgets(session)

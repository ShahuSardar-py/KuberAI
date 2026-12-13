"""The dashboard's agent-added widgets — the part of the dashboard that grows
on its own, separate from the fixed panels (KPIs, cashflow, spend, receivables)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from kuberai.dashboard.schema import Widget
from kuberai.dashboard.service import (
    dismiss_widget,
    list_widgets,
    suggest_from_query,
    suggest_top_uncovered,
)
from kuberai.db.engine import get_sessionmaker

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

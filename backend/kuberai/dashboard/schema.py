"""Widget specs: the contract between agents (which propose them) and the UI (which renders them)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class WidgetSpec(BaseModel):
    id: str
    kind: Literal["chart", "kpi", "table", "feed"]
    title: str
    chart_type: Literal["line", "bar", "area", "pie", "sparkline"] | None = None
    source: str = Field(description="Named data query the widget reads, e.g. 'spend_by_category'")
    params: dict = Field(default_factory=dict)
    position: tuple[int, int, int, int] | None = Field(default=None, description="x, y, w, h on the grid")


class DashboardOp(BaseModel):
    op: Literal["add", "update", "remove"]
    widget: WidgetSpec
    reason: str = ""


class Widget(BaseModel):
    """A WidgetSpec as persisted and resolved for the API: adds why it was
    added, when, and its live data (shape depends on `source`)."""

    id: str
    kind: Literal["chart", "kpi", "table", "feed"]
    title: str
    chart_type: Literal["line", "bar", "area", "pie", "sparkline"] | None
    source: str
    params: dict
    reason: str
    created_at: datetime
    data: dict

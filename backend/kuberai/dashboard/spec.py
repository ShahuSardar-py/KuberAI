"""PanelSpec: the only thing the dashboard agent produces. It names what to
show from a fixed vocabulary; code turns it into a query and a chart."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Chart = Literal["bar", "line", "pie", "kpi", "table"]
Measure = Literal["sum_amount", "count", "sum_gst", "sum_tds"]
GroupBy = Literal["month", "category", "party", "account", "none"]
Range = Literal["all", "this_month", "last_month", "this_quarter", "this_year", "this_fy",
                "last_12_months"]
Direction = Literal["credit", "debit"]

PIE_SLICES = 5  # the palette has five series colors; the rest fold into "Other"
MAX_POINTS = {"bar": 10, "pie": PIE_SLICES, "line": 60, "table": 20, "kpi": 1}


class Filters(BaseModel):
    direction: list[Direction] = []  # credit = money in, debit = money out
    party: str | None = None
    category: str | None = None
    date_from: date | None = None
    date_to: date | None = None  # inclusive

    @field_validator("direction", mode="before")
    @classmethod
    def _as_list(cls, v):
        items = [] if v is None else [v] if isinstance(v, str) else v
        words = {"invoice": "credit", "income": "credit", "revenue": "credit", "in": "credit",
                 "bill": "debit", "expense": "debit", "spend": "debit", "out": "debit"}
        cleaned = [str(x).strip().lower().removesuffix("s") for x in items]
        return [words.get(x, x) for x in cleaned]


class PanelSpec(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    chart: Chart = "bar"
    measure: Measure = "sum_amount"
    group_by: GroupBy = "none"
    filters: Filters = Filters()
    range: Range = "all"

    @field_validator("group_by", mode="before")
    @classmethod
    def _group_alias(cls, v):
        return {None: "none", "client": "party", "vendor": "party", "customer": "party"}.get(v, v)

    @field_validator("filters", mode="before")
    @classmethod
    def _no_null_filters(cls, v):
        return v or {}

    @model_validator(mode="after")
    def _chart_fits_grouping(self):
        if self.group_by == "none":
            self.chart = "kpi"
        elif self.chart == "kpi":
            self.chart = "bar"
        if self.chart == "line" and self.group_by != "month":
            self.chart = "bar"
        return self


def panel_id(spec: PanelSpec) -> str:
    """Same query and chart -> same id, whatever the title says."""
    body = json.dumps(spec.model_dump(mode="json", exclude={"title"}), sort_keys=True)
    return f"panel:{hashlib.sha256(body.encode()).hexdigest()[:16]}"


def date_bounds(spec: PanelSpec, today: date) -> tuple[date | None, date | None]:
    """(start, end) inclusive. Explicit dates win over the named range."""
    f = spec.filters
    if f.date_from or f.date_to:
        return f.date_from, f.date_to
    y, m = today.year, today.month
    month_start = date(y, m, 1)
    if spec.range == "this_month":
        return month_start, today
    if spec.range == "last_month":
        end = date.fromordinal(month_start.toordinal() - 1)
        return end.replace(day=1), end
    if spec.range == "this_quarter":
        return date(y, 3 * ((m - 1) // 3) + 1, 1), today
    if spec.range == "this_year":
        return date(y, 1, 1), today
    if spec.range == "this_fy":  # Indian financial year, April to March
        return date(y if m >= 4 else y - 1, 4, 1), today
    if spec.range == "last_12_months":
        return date(y if m == 12 else y - 1, 1 if m == 12 else m + 1, 1), today
    return None, None


MEASURE_LABEL = {"sum_amount": "Amount", "count": "Count", "sum_gst": "GST", "sum_tds": "TDS"}


def describe(spec: PanelSpec) -> str:
    """Plain-words reading of the spec, so the user can check what was counted."""
    f = spec.filters
    kinds = {"credit": "credits (money in)", "debit": "debits (money out)"}
    parts = [MEASURE_LABEL[spec.measure], " + ".join(kinds[d] for d in f.direction) or "all records"]
    if spec.group_by != "none":
        parts.append(f"by {spec.group_by}")
    if f.party:
        parts.append(f"party contains '{f.party}'")
    if f.category:
        parts.append(f"category contains '{f.category}'")
    if f.date_from or f.date_to:
        parts.append(f"{f.date_from or 'start'} to {f.date_to or 'today'}")
    else:
        parts.append(spec.range.replace("_", " ") if spec.range != "all" else "all time")
    return " · ".join(parts)

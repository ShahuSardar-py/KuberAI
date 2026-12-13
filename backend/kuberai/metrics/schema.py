"""Pydantic shapes for every metric the dashboard reads, plus the cache envelope."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SCRIPT_VERSION = "1"  # bump whenever a compute function's logic changes meaningfully


class MetricResult(BaseModel):
    """What a store.py function returns: the value, what fed it, and its fingerprint."""

    value: dict  # JSON-safe payload (the metric's own model, dumped)
    record_ids: list[str]
    input_hash: str


# --- kpis --------------------------------------------------------------------

class KpiSet(BaseModel):
    cash_position: float  # net cumulative paid inflow - paid outflow (see docstring on compute_kpis)
    burn_this_month: float  # paid outflow - paid inflow, current calendar month
    burn_last_month: float
    runway_months: float | None  # cash_position / burn_this_month; null if not burning
    revenue_this_month: float  # invoice amount (any status) dated this month
    revenue_last_month: float
    receivables_outstanding: float  # unpaid invoice amount
    payables_outstanding: float  # unpaid bill/expense amount


# --- cashflow trend ------------------------------------------------------------

class CashflowMonth(BaseModel):
    month: str  # "2026-12"
    inflow: float
    outflow: float


class CashflowTrend(BaseModel):
    months: list[CashflowMonth]


# --- spend by category ---------------------------------------------------------

class SpendCategory(BaseModel):
    name: str
    amount: float
    share_pct: float
    is_new: bool  # didn't appear as a bill/expense category in the prior period


class SpendByCategory(BaseModel):
    categories: list[SpendCategory]


# --- category trend (used by agent-added dashboard widgets) --------------------

class CategoryMonth(BaseModel):
    month: str
    amount: float


class CategoryTrend(BaseModel):
    category: str
    months: list[CategoryMonth]


# --- receivables aging -----------------------------------------------------------

class ReceivableRow(BaseModel):
    party: str
    due_date: str | None
    amount: float
    status: Literal["due", "overdue", "pending"]
    age_days: int | None  # days past due_date; null if no due_date


class ReceivablesAging(BaseModel):
    rows: list[ReceivableRow]


# --- the combined dashboard response --------------------------------------------

class DashboardMetrics(BaseModel):
    kpis: KpiSet
    cashflow_trend: CashflowTrend
    spend_by_category: SpendByCategory
    receivables_aging: ReceivablesAging
    computed_at: datetime  # oldest of the component snapshots' computed_at — the honest "as of"

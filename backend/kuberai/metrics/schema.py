"""Pydantic shapes for every metric the dashboard reads, plus the cache envelope."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SCRIPT_VERSION = "3"  # bump whenever a compute function's logic changes meaningfully


class MetricResult(BaseModel):
    """What a store.py function returns: the value, what fed it, and its fingerprint."""

    value: dict  # JSON-safe payload (the metric's own model, dumped)
    record_ids: list[str]
    input_hash: str


# --- kpis --------------------------------------------------------------------

class KpiSet(BaseModel):
    cash_position: float  # sum of account balances: opening balance + credits - debits
    burn_this_month: float  # debits - credits, current calendar month
    burn_last_month: float
    runway_months: float | None  # cash_position / burn_this_month; null if not burning
    revenue_this_month: float  # money received (credits) this month
    revenue_last_month: float
    receivables_outstanding: float  # what unpaid invoices still owe
    expenses_this_month: float  # money out (debits) this month
    expenses_last_month: float
    fy_revenue: float  # money in since the financial year began, up to and including this month
    fy_expenses: float  # money out over the same span
    gst_output: float  # GST charged on invoices issued this month (cancelled ones excluded)
    gst_input: float  # GST paid on money-out records this month
    gst_net_payable: float  # output - input; negative means credit to carry forward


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
    is_new: bool  # had no debits in the prior period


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
    overdue_total: float  # what is owed on invoices past their due date
    overdue_count: int


# --- the combined dashboard response --------------------------------------------

class DashboardMetrics(BaseModel):
    kpis: KpiSet
    cashflow_trend: CashflowTrend
    spend_by_category: SpendByCategory
    receivables_aging: ReceivablesAging
    computed_at: datetime  # oldest of the component snapshots' computed_at — the honest "as of"

"""Deterministic metric computation: rows in, a validated value + fingerprint out.

Every function here is pure — same rows, same period, always the same result —
which is what makes `input_hash` meaningful and the snapshot cache trustworthy.
No DB access happens in this file; see queries.py for that.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import date

from kuberai.metrics.schema import (
    SCRIPT_VERSION,
    CashflowMonth,
    CashflowTrend,
    CategoryMonth,
    CategoryTrend,
    KpiSet,
    MetricResult,
    ReceivableRow,
    ReceivablesAging,
    SpendByCategory,
    SpendCategory,
)

UNPAID_STATUSES = {"due", "overdue", "pending"}
OUTFLOW_TYPES = {"bill", "expense"}


def _fingerprint(rows: list[dict], fields: tuple[str, ...]) -> str:
    """A cheap, order-independent digest of the fields a metric actually reads —
    not a full recompute, just enough to notice a correction slipped through
    without the is_stale flag being set."""
    parts = sorted(
        ":".join(str(r.get(f)) for f in ("id", *fields)) for r in rows
    )
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def prev_month(period: str) -> str:
    y, m = (int(x) for x in period.split("-"))
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def month_range(end_period: str, months: int) -> list[str]:
    """`months` month keys ending at (and including) end_period, oldest first."""
    y, m = (int(x) for x in end_period.split("-"))
    out = []
    for _ in range(months):
        out.append(f"{y}-{m:02d}")
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return list(reversed(out))


# --- kpis ---------------------------------------------------------------------

def compute_kpis(rows: list[dict], period: str, cash_position: float) -> MetricResult:
    """`period` is the "as of" month, "YYYY-MM".

    `cash_position` is passed in rather than derived here — it comes from the
    accounts table (kuberai.accounts), which is opening_balance + paid flow
    *per account*, a real source of truth rather than a floating aggregate.
    burn uses each row's realized date (paid_date if set, else its transaction
    date) and stays row-derived, since it's a flow for the period, not a
    balance that needs an opening baseline.
    """
    last_period = prev_month(period)

    def realized_month(r: dict) -> str | None:
        d = r.get("paid_date") or r.get("date")
        return d[:7] if d else None

    paid = [r for r in rows if r.get("status") == "paid"]

    def burn_for(month: str) -> float:
        out = sum(r["amount"] for r in paid if r["type"] in OUTFLOW_TYPES and realized_month(r) == month)
        inn = sum(r["amount"] for r in paid if r["type"] == "invoice" and realized_month(r) == month)
        return out - inn

    def revenue_for(month: str) -> float:
        return sum(r["amount"] for r in rows if r["type"] == "invoice" and (r.get("date") or "")[:7] == month)

    burn_this = burn_for(period)
    value = KpiSet(
        cash_position=cash_position,
        burn_this_month=burn_this,
        burn_last_month=burn_for(last_period),
        runway_months=round(cash_position / burn_this, 1) if burn_this > 0 else None,
        revenue_this_month=revenue_for(period),
        revenue_last_month=revenue_for(last_period),
        receivables_outstanding=sum(
            r["amount"] for r in rows if r["type"] == "invoice" and r.get("status") in UNPAID_STATUSES
        ),
        payables_outstanding=sum(
            r["amount"] for r in rows if r["type"] in OUTFLOW_TYPES and r.get("status") in UNPAID_STATUSES
        ),
    )
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in rows],
        input_hash=hashlib.sha256(
            (_fingerprint(rows, ("amount", "status", "type", "date", "paid_date"))
             + f"cash_position:{cash_position}").encode()
        ).hexdigest(),
    )


# --- cashflow trend -------------------------------------------------------------

def compute_cashflow_trend(rows: list[dict], period: str, months: int = 12) -> MetricResult:
    """`period` is the anchor (last) month of the trailing window, "YYYY-MM".
    Only real, realized months — no forecast/projection is fabricated here."""
    keys = month_range(period, months)
    inflow: dict[str, float] = defaultdict(float)
    outflow: dict[str, float] = defaultdict(float)
    used_ids: list[str] = []

    for r in rows:
        month = (r.get("date") or "")[:7]
        if month not in keys:
            continue
        used_ids.append(r["id"])
        if r["type"] == "invoice":
            inflow[month] += r["amount"]
        elif r["type"] in OUTFLOW_TYPES:
            outflow[month] += r["amount"]

    value = CashflowTrend(
        months=[CashflowMonth(month=k, inflow=inflow[k], outflow=outflow[k]) for k in keys]
    )
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=used_ids,
        input_hash=_fingerprint([r for r in rows if r["id"] in used_ids], ("amount", "type", "date")),
    )


# --- spend by category -----------------------------------------------------------

def compute_spend_by_category(rows: list[dict], period: str) -> MetricResult:
    """`period` is the current month, "YYYY-MM"; compared against the prior
    month to flag a category that's newly appeared (`is_new`)."""
    last_period = prev_month(period)

    this_month = [r for r in rows if (r.get("date") or "")[:7] == period and r["type"] in OUTFLOW_TYPES]
    last_month_categories = {
        r["category"] for r in rows if (r.get("date") or "")[:7] == last_period and r["type"] in OUTFLOW_TYPES
    }

    totals: dict[str, float] = defaultdict(float)
    for r in this_month:
        totals[r["category"]] += r["amount"]
    grand_total = sum(totals.values())

    categories = sorted(
        (
            SpendCategory(
                name=name, amount=amount,
                share_pct=round(amount / grand_total * 100, 1) if grand_total else 0.0,
                is_new=name not in last_month_categories,
            )
            for name, amount in totals.items()
        ),
        key=lambda c: c.amount, reverse=True,
    )
    value = SpendByCategory(categories=categories)

    contributing_ids = [r["id"] for r in this_month]
    # Last month's rows only inform the is_new flag (membership), not a value.
    membership_rows = [r for r in rows if (r.get("date") or "")[:7] == last_period and r["type"] in OUTFLOW_TYPES]
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=contributing_ids + [r["id"] for r in membership_rows],
        input_hash=hashlib.sha256(
            (_fingerprint(this_month, ("amount", "category", "type", "date"))
             + _fingerprint(membership_rows, ("category",))).encode()
        ).hexdigest(),
    )


# --- category trend (feeds an agent-added dashboard widget) --------------------

def compute_category_trend(rows: list[dict], category: str, period: str, months: int = 6) -> MetricResult:
    """Trailing per-month spend for one category — the data behind the chart
    the dashboard agent adds when that category first appears."""
    keys = month_range(period, months)
    totals: dict[str, float] = defaultdict(float)
    used_ids: list[str] = []

    for r in rows:
        if r["category"] != category or r["type"] not in OUTFLOW_TYPES:
            continue
        month = (r.get("date") or "")[:7]
        if month not in keys:
            continue
        used_ids.append(r["id"])
        totals[month] += r["amount"]

    value = CategoryTrend(category=category, months=[CategoryMonth(month=k, amount=totals[k]) for k in keys])
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=used_ids,
        input_hash=_fingerprint([r for r in rows if r["id"] in used_ids], ("amount", "category", "type", "date")),
    )


# --- receivables aging -----------------------------------------------------------

def compute_receivables_aging(rows: list[dict], as_of: date) -> MetricResult:
    unpaid = [r for r in rows if r["type"] == "invoice" and r.get("status") in UNPAID_STATUSES]

    def age_days(r: dict) -> int | None:
        if not r.get("due_date"):
            return None
        return (as_of - date.fromisoformat(r["due_date"])).days

    out_rows = sorted(
        (
            ReceivableRow(
                party=r["party"], due_date=r.get("due_date"), amount=r["amount"],
                status=r["status"], age_days=age_days(r),
            )
            for r in unpaid
        ),
        key=lambda r: (r.due_date is None, r.due_date or ""),
    )
    value = ReceivablesAging(rows=out_rows)
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in unpaid],
        input_hash=_fingerprint(unpaid, ("amount", "status", "due_date", "party")),
    )


__all__ = [
    "SCRIPT_VERSION",
    "compute_cashflow_trend",
    "compute_category_trend",
    "compute_kpis",
    "compute_receivables_aging",
    "compute_spend_by_category",
]

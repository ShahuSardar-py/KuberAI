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

UNPAID_STATUSES = {"due", "overdue"}  # invoice statuses that still count as receivable
UNCATEGORISED = "Uncategorised"


def _flows(rows: list[dict]) -> list[dict]:
    """Real money in/out: transfers between a firm's own accounts are neither."""
    return [r for r in rows if not r.get("is_transfer")]


def _month(r: dict) -> str:
    return (r.get("date") or "")[:7]


def _category(r: dict) -> str:
    return r.get("category") or UNCATEGORISED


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

def compute_kpis(
    rows: list[dict], invoice_rows: list[dict], period: str, cash_position: float,
    fy_start: str | None = None,
) -> MetricResult:
    """`period` is the "as of" month, "YYYY-MM". `rows` are the records (credits
    and debits); `invoice_rows` are the invoices, which alone decide receivables.

    `cash_position` is passed in rather than derived here — it is the sum of
    account balances (opening balance + credits - debits per account), a real
    source of truth rather than a floating aggregate. Burn and revenue are
    flows for the month, read straight from the records.

    `fy_start` ("YYYY-MM-DD") is the first day of the financial year containing
    `period`; without it the year is taken to be the calendar year.
    GST: output is what invoices issued this month charged, input is what the
    month's money-out records paid. Money-in records are left out of output so a
    sale recorded as both an invoice and a receipt is not counted twice.
    """
    fy_start = fy_start or f"{period[:4]}-01-01"
    last_period = prev_month(period)
    flows = _flows(rows)

    def total(direction: str, month: str) -> float:
        return sum(r["amount"] for r in flows if r["direction"] == direction and _month(r) == month)

    def burn_for(month: str) -> float:
        return total("debit", month) - total("credit", month)

    burn_this = burn_for(period)
    fy_flows = [r for r in flows if r["date"] >= fy_start and _month(r) <= period]
    gst_output = round(sum(
        r.get("gst_amount") or 0 for r in invoice_rows
        if r.get("status") != "cancelled" and (r.get("issue_date") or "")[:7] == period), 2)
    gst_input = round(sum(
        r.get("gst_amount") or 0 for r in flows if r["direction"] == "debit" and _month(r) == period), 2)
    value = KpiSet(
        cash_position=cash_position,
        burn_this_month=burn_this,
        burn_last_month=burn_for(last_period),
        runway_months=round(cash_position / burn_this, 1) if burn_this > 0 else None,
        revenue_this_month=total("credit", period),
        revenue_last_month=total("credit", last_period),
        receivables_outstanding=sum(
            r.get("outstanding", r["amount"]) for r in invoice_rows if r.get("status") in UNPAID_STATUSES
        ),
        expenses_this_month=total("debit", period),
        expenses_last_month=total("debit", last_period),
        fy_revenue=round(sum(r["amount"] for r in fy_flows if r["direction"] == "credit"), 2),
        fy_expenses=round(sum(r["amount"] for r in fy_flows if r["direction"] == "debit"), 2),
        gst_output=gst_output,
        gst_input=gst_input,
        gst_net_payable=round(gst_output - gst_input, 2),
    )
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in flows],
        input_hash=hashlib.sha256(
            (_fingerprint(rows, ("amount", "direction", "date", "gst_amount"))
             + _fingerprint(invoice_rows, ("amount", "status", "outstanding", "issue_date", "gst_amount"))
             + f"cash_position:{cash_position}fy_start:{fy_start}").encode()
        ).hexdigest(),
    )


# --- cashflow trend -------------------------------------------------------------

def compute_cashflow_trend(rows: list[dict], period: str, months: int = 12) -> MetricResult:
    """`period` is the anchor (last) month of the trailing window, "YYYY-MM".
    Only real, realized months — no forecast/projection is fabricated here."""
    keys = month_range(period, months)
    inflow: dict[str, float] = defaultdict(float)
    outflow: dict[str, float] = defaultdict(float)
    used = [r for r in _flows(rows) if _month(r) in keys]

    for r in used:
        (inflow if r["direction"] == "credit" else outflow)[_month(r)] += r["amount"]

    value = CashflowTrend(
        months=[CashflowMonth(month=k, inflow=inflow[k], outflow=outflow[k]) for k in keys]
    )
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in used],
        input_hash=_fingerprint(used, ("amount", "direction", "date")),
    )


# --- spend by category -----------------------------------------------------------

def compute_spend_by_category(rows: list[dict], period: str) -> MetricResult:
    """Debits by category for `period` ("YYYY-MM"); compared against the prior
    month to flag a category that's newly appeared (`is_new`)."""
    last_period = prev_month(period)
    debits = [r for r in _flows(rows) if r["direction"] == "debit"]
    this_month = [r for r in debits if _month(r) == period]
    membership_rows = [r for r in debits if _month(r) == last_period]
    last_month_categories = {_category(r) for r in membership_rows}

    totals: dict[str, float] = defaultdict(float)
    for r in this_month:
        totals[_category(r)] += r["amount"]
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
    # Last month's rows only inform the is_new flag (membership), not a value.
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in this_month + membership_rows],
        input_hash=hashlib.sha256(
            (_fingerprint(this_month, ("amount", "category", "date"))
             + _fingerprint(membership_rows, ("category",))).encode()
        ).hexdigest(),
    )


# --- category trend (feeds an agent-added dashboard widget) --------------------

def compute_category_trend(rows: list[dict], category: str, period: str, months: int = 6) -> MetricResult:
    """Trailing per-month spend for one category — the data behind the chart
    the dashboard agent adds when that category first appears."""
    keys = month_range(period, months)
    totals: dict[str, float] = defaultdict(float)
    used = [
        r for r in _flows(rows)
        if r["direction"] == "debit" and _category(r) == category and _month(r) in keys
    ]
    for r in used:
        totals[_month(r)] += r["amount"]

    value = CategoryTrend(category=category, months=[CategoryMonth(month=k, amount=totals[k]) for k in keys])
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[r["id"] for r in used],
        input_hash=_fingerprint(used, ("amount", "category", "date")),
    )


# --- receivables aging -----------------------------------------------------------

def compute_receivables_aging(invoice_rows: list[dict], as_of: date) -> MetricResult:
    """Unpaid invoices, what each still owes, and how late it is."""
    unpaid = [r for r in invoice_rows if r.get("status") in UNPAID_STATUSES]

    def age_days(r: dict) -> int | None:
        if not r.get("due_date"):
            return None
        return (as_of - date.fromisoformat(r["due_date"])).days

    out_rows = sorted(
        (
            ReceivableRow(
                party=r["party"], due_date=r.get("due_date"), amount=r.get("outstanding", r["amount"]),
                status=r["status"], age_days=age_days(r),
            )
            for r in unpaid
        ),
        key=lambda r: (r.due_date is None, r.due_date or ""),
    )
    overdue = [r for r in out_rows if r.status == "overdue" or (r.age_days or 0) > 0]
    value = ReceivablesAging(
        rows=out_rows, overdue_total=round(sum(r.amount for r in overdue), 2), overdue_count=len(overdue))
    return MetricResult(
        value=value.model_dump(mode="json"),
        record_ids=[],  # lineage ids point at records; invoices are not records
        input_hash=_fingerprint(unpaid, ("amount", "status", "due_date", "party", "outstanding")),
    )


__all__ = [
    "SCRIPT_VERSION",
    "compute_cashflow_trend",
    "compute_category_trend",
    "compute_kpis",
    "compute_receivables_aging",
    "compute_spend_by_category",
]

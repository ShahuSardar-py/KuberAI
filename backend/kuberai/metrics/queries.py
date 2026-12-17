"""Fetches the rows a metric needs, normalized to plain JSON-safe dicts.

Kept deliberately thin and dumb: all metric-specific filtering/aggregation
happens in store.py on the returned dicts, so that logic stays pure Python
and unit-testable without a database.
"""

from __future__ import annotations

from datetime import date as date_type
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import accounts, allocations, categories, clients, invoices, transactions
from kuberai.transactions.settlement import outstanding


def _to_plain(row: Any) -> dict:
    def conv(v):
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, date_type):
            return v.isoformat()
        if hasattr(v, "hex"):  # UUID
            return str(v)
        return v

    return {k: conv(v) for k, v in dict(row).items()}


def _records_select():
    """Every record as the metric functions see it: direction + positive amount."""
    return (
        select(
            transactions.c.id, transactions.c.date, transactions.c.amount.label("signed"),
            transactions.c.is_transfer, transactions.c.gst_amount, categories.c.name.label("category"),
            func.coalesce(transactions.c.party, clients.c.name).label("party"),
            accounts.c.name.label("account"),
        )
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .outerjoin(categories, categories.c.id == transactions.c.category_id)
        .outerjoin(clients, clients.c.id == transactions.c.party_id)
    )


def _record(row: Any) -> dict:
    r = _to_plain(row)
    signed = r.pop("signed")
    return {**r, "direction": "credit" if signed > 0 else "debit", "amount": abs(signed)}


async def fetch_all_rows(session: AsyncSession) -> list[dict]:
    """Every record — full history."""
    return [_record(r) for r in (await session.execute(_records_select())).mappings().all()]


async def fetch_rows_in_range(session: AsyncSession, start: str, end_exclusive: str) -> list[dict]:
    """Records with `date` in [start, end_exclusive) — callers pass ISO date
    strings; converted to real `date` objects here since `transactions.date` is a
    Postgres DATE column and asyncpg won't implicitly cast a bound string."""
    start_d = date_type.fromisoformat(start)
    end_d = date_type.fromisoformat(end_exclusive)
    rows = (
        await session.execute(
            _records_select().where(transactions.c.date >= start_d, transactions.c.date < end_d)
        )
    ).mappings().all()
    return [_record(r) for r in rows]


async def fetch_invoice_rows(session: AsyncSession) -> list[dict]:
    """Invoices with what each still owes (part-paid ones owe less than the invoice amount)."""
    paid = (
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.invoice_id == invoices.c.id)
        .scalar_subquery()
    )
    rows = (await session.execute(
        select(
            invoices.c.id, invoices.c.status, invoices.c.amount, invoices.c.tds_amount,
            invoices.c.gst_amount, invoices.c.issue_date, invoices.c.due_date,
            clients.c.name.label("party"), paid.label("paid"),
        ).join(clients, clients.c.id == invoices.c.client_id)
    )).mappings().all()
    out = []
    for r in map(_to_plain, rows):
        paid_amount = r.pop("paid")
        out.append({**r, "outstanding": outstanding(r["status"], r["amount"], r["tds_amount"] or 0, paid_amount)})
    return out

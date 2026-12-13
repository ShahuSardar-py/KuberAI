"""Fetches the `records` rows a metric needs, normalized to plain JSON-safe dicts.

Kept deliberately thin and dumb: all metric-specific filtering/aggregation
happens in store.py on the returned dicts, so that logic stays pure Python
and unit-testable without a database.
"""

from __future__ import annotations

from datetime import date as date_type
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import records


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


async def fetch_all_rows(session: AsyncSession) -> list[dict]:
    """Every record — used where a metric needs full history (cash position,
    receivables aging can span very old overdue invoices)."""
    rows = (await session.execute(select(records))).mappings().all()
    return [_to_plain(r) for r in rows]


async def fetch_rows_in_range(session: AsyncSession, start: str, end_exclusive: str) -> list[dict]:
    """Records with `date` in [start, end_exclusive) — ISO date strings."""
    rows = (
        await session.execute(
            select(records).where(records.c.date >= start, records.c.date < end_exclusive)
        )
    ).mappings().all()
    return [_to_plain(r) for r in rows]

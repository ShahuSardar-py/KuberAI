"""Writes validated rows into the `records` table."""

from __future__ import annotations

from datetime import date as date_type
from decimal import Decimal

from kuberai.db.engine import get_sessionmaker
from kuberai.db.models import records

_DATE_FIELDS = {"date", "due_date", "paid_date"}
_AMOUNT_FIELDS = {"amount", "gst_amount", "tds_amount"}


def _to_db_row(row: dict) -> dict:
    """asyncpg wants real Python types (date, Decimal), not the JSON-safe
    strings transform_row() produces — convert here, right before insert."""
    out: dict = {}
    for k, v in row.items():
        if v is None or v == "":
            out[k] = None
        elif k in _DATE_FIELDS:
            out[k] = date_type.fromisoformat(v) if isinstance(v, str) else v
        elif k in _AMOUNT_FIELDS:
            out[k] = Decimal(v) if isinstance(v, str) else v
        else:
            out[k] = v
    return out


async def commit_rows(rows: list[dict], source: str = "csv_upload") -> int:
    """Bulk-insert validated record dicts (as produced by validate.transform_row),
    then eagerly refresh account balances and the dashboard's metric snapshots
    so the numbers are current the moment this returns, not on the next
    unlucky stale read."""
    if not rows:
        return 0
    db_rows = [_to_db_row(row) for row in rows]
    payload = [{**db_row, "source": source, "raw": row} for db_row, row in zip(db_rows, rows, strict=True)]
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await session.execute(records.insert(), payload)

    from kuberai.accounts.service import sync_accounts
    from kuberai.metrics.snapshots import recompute_dashboard

    async with sm() as session, session.begin():
        await sync_accounts(session, db_rows)  # provision new account names, refresh balances
    async with sm() as session, session.begin():
        await recompute_dashboard(session)  # cash_position reads through the accounts table above

    return len(rows)

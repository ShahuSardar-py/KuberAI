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
    """Bulk-insert validated record dicts (as produced by validate.transform_row)."""
    if not rows:
        return 0
    payload = [{**_to_db_row(row), "source": source, "raw": row} for row in rows]
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await session.execute(records.insert(), payload)
    return len(rows)

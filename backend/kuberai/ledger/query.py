"""Runs a validated query in a read-only transaction as the `kuber_ledger` role."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncConnection

from kuberai.db.engine import get_engine
from kuberai.ledger.guard import validate_sql

ROLE = "kuber_ledger"
MAX_ROWS = 50
TIMEOUT_MS = 5000


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[list]
    truncated: bool = False


async def ensure_ledger_role(conn: AsyncConnection) -> None:
    """Idempotent. The role cannot log in; queries switch to it per transaction."""
    for stmt in (
        (f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROLE}') "
         f"THEN CREATE ROLE {ROLE} NOLOGIN; END IF; END $$"),
        f"GRANT USAGE ON SCHEMA public TO {ROLE}",
        f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}",
        f"GRANT SELECT ON ledger TO {ROLE}",
        f"GRANT {ROLE} TO CURRENT_USER",
    ):
        await conn.exec_driver_sql(stmt)


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, date):
        return v.isoformat()
    return v if v is None or isinstance(v, (int, float, str, bool)) else str(v)


async def run_query(sql: str) -> QueryResult:
    safe = validate_sql(sql)
    async with get_engine().connect() as conn:  # never committed
        await conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        await conn.exec_driver_sql(f"SET LOCAL statement_timeout = {TIMEOUT_MS}")
        await conn.exec_driver_sql(f"SET LOCAL ROLE {ROLE}")
        result = await conn.exec_driver_sql(safe)
        rows = result.fetchmany(MAX_ROWS + 1)
        return QueryResult(
            columns=list(result.keys()),
            rows=[[_plain(v) for v in r] for r in rows[:MAX_ROWS]],
            truncated=len(rows) > MAX_ROWS,
        )

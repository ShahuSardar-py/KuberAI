"""Writes validated rows into the transaction list."""

from __future__ import annotations

from kuberai.accounts.service import sync_accounts
from kuberai.compliance.service import scan_new_records
from kuberai.db.engine import get_sessionmaker
from kuberai.metrics.snapshots import recompute_dashboard
from kuberai.transactions.service import ImportResult, import_records


async def commit_rows(
    rows: list[tuple[dict, dict[str, str]]], default_account: str = "", filename: str | None = None,
) -> ImportResult:
    """`rows`: (validated data from validate.transform_row, the row as uploaded).
    Then refresh balances and the dashboard's snapshots so the numbers are
    current the moment this returns."""
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        result = await import_records(session, rows, default_account, filename)
    async with sm() as session, session.begin():
        await sync_accounts(session)
    async with sm() as session, session.begin():
        await recompute_dashboard(session)
    await scan_new_records()
    return result

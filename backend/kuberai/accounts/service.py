"""Orchestration: provision accounts seen in ingestion, keep balances current,
and let a user correct an opening balance."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts import queries, store
from kuberai.accounts.schema import Account


async def sync_accounts(session: AsyncSession, new_rows: list[dict] | None = None) -> None:
    """Auto-provision any account name introduced by `new_rows` (an ingestion
    batch), then recompute every account's current_balance from scratch.
    Recomputing everything (rather than applying a delta) is simpler and
    matches the metric-snapshot philosophy: balances are always a pure
    function of (opening_balance, paid records), never hand-patched."""
    if new_rows:
        await queries.ensure_accounts(session, store.account_names_in(new_rows))

    existing = await queries.fetch_accounts(session)
    if not existing:
        return
    opening = {a["name"]: a["opening_balance"] for a in existing}
    paid_rows = await queries.fetch_paid_rows(session)
    balances = store.compute_balances(paid_rows, opening)
    await queries.update_balances(session, balances, datetime.now(UTC))


async def set_opening_balance(session: AsyncSession, account_id: str, amount: float, as_of: date | None) -> None:
    await queries.set_opening_balance(session, account_id, amount, as_of or date.today())
    await sync_accounts(session)  # re-derive current_balance against the new baseline


async def create_account(
    session: AsyncSession, name: str, currency: str, opening_balance: float, opening_balance_date: date | None,
) -> str:
    name = name.strip()
    if not name:
        raise ValueError("Account name must not be empty")
    account_id = await queries.create_account(
        session, name, currency.strip().upper() or "INR", opening_balance, opening_balance_date or date.today(),
    )
    await sync_accounts(session)
    return account_id


async def list_accounts(session: AsyncSession) -> list[Account]:
    rows = await queries.fetch_accounts(session)
    return [
        Account(
            id=r["id"], name=r["name"], currency=r["currency"],
            opening_balance=r["opening_balance"], opening_balance_date=r["opening_balance_date"],
            current_balance=r["current_balance"], balance_updated_at=r["balance_updated_at"],
        )
        for r in rows
    ]


async def total_balance(session: AsyncSession) -> float:
    rows = await queries.fetch_accounts(session)
    return sum(r["current_balance"] for r in rows)

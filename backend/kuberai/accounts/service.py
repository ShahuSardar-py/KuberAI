"""Orchestration: provision accounts seen in ingestion, keep balances current,
and let a user correct an opening balance."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts import queries, store
from kuberai.accounts.schema import Account, UpdateAccount


async def sync_accounts(session: AsyncSession) -> None:
    """Recompute every account's current_balance from scratch. Recomputing
    everything (rather than applying a delta) is simpler and matches the
    metric-snapshot philosophy: a balance is always opening balance + credits
    - debits, never hand-patched."""
    existing = await queries.fetch_accounts(session)
    if not existing:
        return
    opening = {a["name"]: a["opening_balance"] for a in existing}
    balances = store.compute_balances(await queries.fetch_movement(session), opening)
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


async def list_accounts(session: AsyncSession, include_archived: bool = True) -> list[Account]:
    rows = await queries.fetch_accounts(session)
    return [
        Account(
            id=r["id"], name=r["name"], currency=r["currency"], kind=r["kind"],
            bank_name=r.get("bank_name"), account_last4=r.get("account_last4"),
            archived=bool(r["archived"]),
            opening_balance=r["opening_balance"], opening_balance_date=r["opening_balance_date"],
            current_balance=r["current_balance"], balance_updated_at=r["balance_updated_at"],
        )
        for r in rows
        if include_archived or not r["archived"]
    ]


async def update_account(session: AsyncSession, account_id: str, body: UpdateAccount) -> None:
    values: dict = {}
    if body.name is not None:
        values["name"] = body.name
    if body.kind is not None:
        values["kind"] = body.kind
    if body.bank_name is not None:
        values["bank_name"] = None if body.bank_name.strip() == "" else body.bank_name.strip()[:128]
    if body.account_last4 is not None:
        values["account_last4"] = None if body.account_last4 == "" else body.account_last4
    if body.currency is not None:
        values["currency"] = body.currency.strip().upper() or "INR"
    if not values:
        return
    done = await queries.update_account(session, account_id, values)
    if done == 0:
        raise ValueError("Account not found")
    if "name" in values:
        # balance rows are keyed by name; re-sync so balance_updated_at reflects the new name
        await sync_accounts(session)


async def archive_account(session: AsyncSession, account_id: str, archived: bool) -> None:
    done = await queries.update_account(session, account_id, {"archived": archived})
    if done == 0:
        raise ValueError("Account not found")


async def delete_account(session: AsyncSession, account_id: str) -> None:
    """Only allowed for empty accounts: a transaction FK to accounts uses RESTRICT, so an account
    with history cannot be deleted. Archive it instead."""
    used = await queries.account_has_transactions(session, account_id)
    if used:
        raise ValueError(
            "This account has records. Delete the records first, or archive the account instead.")
    done = await queries.delete_account(session, account_id)
    if done == 0:
        raise ValueError("Account not found")


async def total_balance(session: AsyncSession) -> float:
    rows = await queries.fetch_accounts(session)
    return sum(r["current_balance"] for r in rows)

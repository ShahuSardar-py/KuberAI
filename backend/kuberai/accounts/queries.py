"""DB fetch/upsert for the `accounts` table and the records that feed it."""

from __future__ import annotations

from datetime import date as date_type
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import accounts, transactions

DEFAULT_TENANT = "default"
DEFAULT_WORKSPACE = "default"


def _to_plain(row: Any) -> dict:
    def conv(v):
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, date_type):
            return v.isoformat()
        if hasattr(v, "hex"):
            return str(v)
        return v

    return {k: conv(v) for k, v in dict(row).items()}


async def fetch_accounts(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> list[dict]:
    rows = (
        await session.execute(
            select(accounts).where(accounts.c.tenant_id == tenant_id, accounts.c.workspace_id == workspace_id)
        )
    ).mappings().all()
    return [_to_plain(r) for r in rows]


async def fetch_movement(session: AsyncSession) -> dict[str, float]:
    """Credits minus debits per account name, over every record."""
    rows = (await session.execute(
        select(accounts.c.name, func.sum(transactions.c.amount))
        .join(transactions, transactions.c.account_id == accounts.c.id)
        .group_by(accounts.c.name)
    )).all()
    return {name: float(total) for name, total in rows}


async def ensure_accounts(
    session: AsyncSession, names: set[str],
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> None:
    """Create any account name not already on file, with opening_balance 0."""
    if not names:
        return
    stmt = pg_insert(accounts).values(
        [{"tenant_id": tenant_id, "workspace_id": workspace_id, "name": n} for n in names]
    )
    stmt = stmt.on_conflict_do_nothing(constraint="uq_account_scope_name")
    await session.execute(stmt)


async def update_balances(session: AsyncSession, balances: dict[str, float], computed_at) -> None:
    for name, balance in balances.items():
        await session.execute(
            accounts.update()
            .where(accounts.c.name == name)
            .values(current_balance=balance, balance_updated_at=computed_at)
        )


async def set_opening_balance(
    session: AsyncSession, account_id: str, amount: float, as_of,
) -> None:
    await session.execute(
        accounts.update()
        .where(accounts.c.id == account_id)
        .values(opening_balance=amount, opening_balance_date=as_of)
    )


async def create_account(
    session: AsyncSession, name: str, currency: str, opening_balance: float, opening_balance_date,
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> str:
    """Returns the new account's id, or raises ValueError if the name is taken."""
    stmt = pg_insert(accounts).values(
        tenant_id=tenant_id, workspace_id=workspace_id, name=name, currency=currency,
        opening_balance=opening_balance, opening_balance_date=opening_balance_date,
        current_balance=opening_balance,
    )
    stmt = stmt.on_conflict_do_nothing(constraint="uq_account_scope_name").returning(accounts.c.id)
    result = (await session.execute(stmt)).scalar_one_or_none()
    if result is None:
        raise ValueError(f"An account named {name!r} already exists")
    return str(result)


async def update_account(session: AsyncSession, account_id: str, values: dict) -> int:
    result = await session.execute(accounts.update().where(accounts.c.id == account_id).values(**values))
    return result.rowcount


async def account_has_transactions(session: AsyncSession, account_id: str) -> bool:
    exists = await session.execute(
        select(transactions.c.id).where(transactions.c.account_id == account_id).limit(1))
    return exists.first() is not None


async def delete_account(session: AsyncSession, account_id: str) -> int:
    result = await session.execute(accounts.delete().where(accounts.c.id == account_id))
    return result.rowcount

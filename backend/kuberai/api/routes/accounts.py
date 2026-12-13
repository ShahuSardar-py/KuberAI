"""Accounts: list balances, and correct an opening balance against a real bank statement."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from kuberai.accounts.schema import Account, CreateAccount, SetOpeningBalance
from kuberai.accounts.service import create_account, list_accounts, set_opening_balance
from kuberai.db.engine import get_sessionmaker

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("", response_model=list[Account])
async def get_accounts() -> list[Account]:
    sm = get_sessionmaker()
    async with sm() as session:
        return await list_accounts(session)


@router.post("", response_model=list[Account], status_code=201)
async def post_account(body: CreateAccount) -> list[Account]:
    """Create a new account, e.g. a bank account that has no transactions yet."""
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        try:
            await create_account(
                session, body.name, body.currency, body.opening_balance, body.opening_balance_date
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    from kuberai.metrics.snapshots import recompute_dashboard

    async with sm() as session, session.begin():
        await recompute_dashboard(session)

    async with sm() as session:
        return await list_accounts(session)


@router.patch("/{account_id}/opening-balance", response_model=list[Account])
async def patch_opening_balance(account_id: str, body: SetOpeningBalance) -> list[Account]:
    """Correct an account's opening balance to match its real statement. This
    also refreshes the dashboard's cash-position KPI, since it reads through
    the accounts table."""
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await set_opening_balance(session, account_id, body.opening_balance, body.opening_balance_date)

    from kuberai.metrics.snapshots import recompute_dashboard

    async with sm() as session, session.begin():
        await recompute_dashboard(session)

    async with sm() as session:
        accounts = await list_accounts(session)
    if not any(a.id == account_id for a in accounts):
        raise HTTPException(status_code=404, detail="Account not found")
    return accounts

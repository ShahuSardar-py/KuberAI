"""Records: the list of money in and out, manual entry, and invoice links."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import APIRouter, HTTPException

from kuberai.accounts.service import sync_accounts
from kuberai.compliance.service import scan_new_records
from kuberai.db.engine import get_sessionmaker
from kuberai.metrics.snapshots import recompute_dashboard
from kuberai.transactions import service
from kuberai.transactions.schema import (
    LinkIn,
    ManualTransactionIn,
    Transaction,
)

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@asynccontextmanager
async def _write():
    """One database transaction, then refresh balances and dashboard figures."""
    sm = get_sessionmaker()
    try:
        async with sm() as session, session.begin():
            yield session
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    async with sm() as session, session.begin():
        await sync_accounts(session)
        await recompute_dashboard(session)
    await scan_new_records()


async def _list() -> list[Transaction]:
    async with get_sessionmaker()() as session:
        return await service.list_transactions(session)


@router.get("", response_model=list[Transaction])
async def get_transactions() -> list[Transaction]:
    return await _list()


@router.post("", response_model=list[Transaction], status_code=201)
async def post_transaction(body: ManualTransactionIn) -> list[Transaction]:
    async with _write() as session:
        await service.add_manual(session, body)
    return await _list()


@router.post("/{transaction_id}/link", response_model=list[Transaction])
async def link(transaction_id: str, body: LinkIn) -> list[Transaction]:
    async with _write() as session:
        await service.link_invoice(session, transaction_id, body.invoice_id)
    return await _list()


@router.delete("/{transaction_id}", response_model=list[Transaction])
async def delete(transaction_id: str) -> list[Transaction]:
    async with _write() as session:
        await service.delete_transaction(session, transaction_id)
    return await _list()

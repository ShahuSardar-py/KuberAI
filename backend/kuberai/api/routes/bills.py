"""Vendor invoices (bills): always created against an existing party (vendor), stored in `clients`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from kuberai.bills.schema import Bill, BillIn, BillPaymentIn, BillStatusUpdate, Installment
from kuberai.bills.service import (
    create_bill,
    list_bills,
    list_installments,
    record_payment,
    refresh_overdue,
    set_status,
)
from kuberai.db.engine import get_sessionmaker

router = APIRouter(prefix="/api/bills", tags=["bills"])


async def _refreshed_list() -> list[Bill]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await refresh_overdue(session)
    async with sm() as session:
        return await list_bills(session)


async def _resync() -> None:
    from kuberai.accounts.service import sync_accounts
    from kuberai.compliance.service import scan_new_records
    from kuberai.metrics.snapshots import recompute_dashboard

    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await sync_accounts(session)
    async with sm() as session, session.begin():
        await recompute_dashboard(session)
    await scan_new_records()


@router.get("", response_model=list[Bill])
async def get_bills() -> list[Bill]:
    return await _refreshed_list()


@router.post("", response_model=list[Bill], status_code=201)
async def post_bill(body: BillIn) -> list[Bill]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        try:
            await create_bill(session, body)
        except ValueError as exc:
            status_code = 409 if "already exists" in str(exc) else 404
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    await _resync()
    return await _refreshed_list()


@router.get("/{bill_id}/installments", response_model=list[Installment])
async def get_bill_installments(bill_id: str) -> list[Installment]:
    sm = get_sessionmaker()
    async with sm() as session:
        return await list_installments(session, bill_id)


@router.post("/{bill_id}/payments", response_model=list[Bill], status_code=201)
async def post_bill_payment(bill_id: str, body: BillPaymentIn) -> list[Bill]:
    sm = get_sessionmaker()
    try:
        async with sm() as session, session.begin():
            await record_payment(session, bill_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await _resync()
    return await _refreshed_list()


@router.patch("/{bill_id}/status", response_model=list[Bill])
async def patch_bill_status(bill_id: str, body: BillStatusUpdate) -> list[Bill]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        try:
            await set_status(session, bill_id, body.status, body.paid_date, body.account)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _resync()
    return await _refreshed_list()

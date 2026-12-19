"""Invoices: always created against an existing client."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from kuberai.bills.schema import Installment
from kuberai.db.engine import get_sessionmaker
from kuberai.invoices.schema import Invoice, InvoiceIn, InvoicePaymentIn, InvoiceStatusUpdate
from kuberai.invoices.service import (
    create_invoice,
    list_installments,
    list_invoices,
    record_payment,
    refresh_overdue,
    set_status,
)

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


async def _refreshed_list() -> list[Invoice]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await refresh_overdue(session)
    async with sm() as session:
        return await list_invoices(session)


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


@router.get("", response_model=list[Invoice])
async def get_invoices() -> list[Invoice]:
    return await _refreshed_list()


@router.post("", response_model=list[Invoice], status_code=201)
async def post_invoice(body: InvoiceIn) -> list[Invoice]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        try:
            await create_invoice(session, body)
        except ValueError as exc:
            status_code = 409 if "already exists" in str(exc) else 404
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    await _resync()
    return await _refreshed_list()


@router.patch("/{invoice_id}/status", response_model=list[Invoice])
async def patch_invoice_status(invoice_id: str, body: InvoiceStatusUpdate) -> list[Invoice]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        try:
            await set_status(session, invoice_id, body.status, body.paid_date, body.account)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    await _resync()
    return await _refreshed_list()


@router.get("/{invoice_id}/installments", response_model=list[Installment])
async def get_invoice_installments(invoice_id: str) -> list[Installment]:
    sm = get_sessionmaker()
    async with sm() as session:
        return await list_installments(session, invoice_id)


@router.post("/{invoice_id}/payments", response_model=list[Invoice], status_code=201)
async def post_invoice_payment(invoice_id: str, body: InvoicePaymentIn) -> list[Invoice]:
    sm = get_sessionmaker()
    try:
        async with sm() as session, session.begin():
            await record_payment(
                session, invoice_id, body.date, body.amount, body.account,
                body.tds_amount, body.reference, body.notes,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await _resync()
    return await _refreshed_list()

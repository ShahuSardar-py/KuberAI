"""Create/transition invoices, mirroring each into `records` (type="invoice")
so the metric store treats it exactly like an ingested row — same receivables
aging, revenue and (once paid) cash-position math, no separate code path."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.clients import queries as client_queries
from kuberai.db.models import records
from kuberai.invoices import queries
from kuberai.invoices.schema import Invoice, InvoiceIn


def _derived_status(due_date: str, as_of: date) -> str:
    return "overdue" if date.fromisoformat(due_date) < as_of else "due"


def _dec(v: float | None) -> Decimal | None:
    return Decimal(str(v)) if v is not None else None


def _row_from(data: dict) -> Invoice:
    return Invoice(
        id=data["id"], client_id=data["client_id"], client_name=data["client_name"],
        invoice_number=data["invoice_number"], issue_date=data["issue_date"], due_date=data["due_date"],
        category=data["category"], amount=data["amount"], gst_amount=data["gst_amount"],
        tds_amount=data["tds_amount"], currency=data["currency"], status=data["status"],
        paid_date=data["paid_date"], account=data["account"], notes=data["notes"], created_at=data["created_at"],
    )


async def list_invoices(session: AsyncSession) -> list[Invoice]:
    rows = await queries.fetch_invoices(session)
    return [_row_from(r) for r in rows]


async def create_invoice(session: AsyncSession, body: InvoiceIn) -> str:
    client = await client_queries.fetch_client(session, body.client_id)
    if client is None:
        raise ValueError("Client not found")

    number = body.invoice_number or await queries.next_invoice_number(session)
    status = _derived_status(body.due_date.isoformat(), date.today())

    record_id = (
        await session.execute(
            records.insert()
            .values(
                date=body.issue_date, type="invoice", party=client["name"], category=body.category,
                amount=_dec(body.amount), gst_amount=_dec(body.gst_amount), tds_amount=_dec(body.tds_amount),
                currency=body.currency, status=status, due_date=body.due_date,
                reference=number, notes=body.notes, source="invoice",
            )
            .returning(records.c.id)
        )
    ).scalar_one()

    try:
        invoice_id = await queries.insert_invoice(
            session,
            {
                "client_id": body.client_id, "record_id": record_id, "invoice_number": number,
                "issue_date": body.issue_date, "due_date": body.due_date, "category": body.category,
                "amount": _dec(body.amount), "gst_amount": _dec(body.gst_amount), "tds_amount": _dec(body.tds_amount),
                "currency": body.currency, "status": status, "notes": body.notes,
            },
        )
    except IntegrityError as exc:
        raise ValueError(f"Invoice number {number!r} already exists") from exc

    return invoice_id


async def set_status(
    session: AsyncSession, invoice_id: str, status: str, paid_date: date | None, account: str | None
) -> None:
    invoice = await queries.fetch_invoice(session, invoice_id)
    if invoice is None:
        raise ValueError("Invoice not found")

    values: dict = {"status": status, "paid_date": None, "account": None}
    if status == "paid":
        values["paid_date"] = paid_date or date.today()
        values["account"] = account
    elif status == "due":
        values["status"] = _derived_status(invoice["due_date"], date.today())

    await queries.update_invoice(session, invoice_id, **values)
    if invoice["record_id"] is not None:
        await session.execute(records.update().where(records.c.id == invoice["record_id"]).values(**values))


async def refresh_overdue(session: AsyncSession) -> None:
    """Flip any invoice still 'due' past its due date to 'overdue'. Called on
    every list so status is correct on read, without a background job —
    the same recompute-on-read idea as metrics.snapshots."""
    today = date.today()
    for r in await queries.fetch_invoices(session):
        if r["status"] == "due" and date.fromisoformat(r["due_date"]) < today:
            await queries.update_invoice(session, r["id"], status="overdue")
            if r["record_id"] is not None:
                await session.execute(
                    records.update().where(records.c.id == r["record_id"]).values(status="overdue")
                )

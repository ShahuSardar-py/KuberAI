"""Create/transition invoices. An invoice is a document (what was billed); the
money received against it is a credit in the records list, linked by an
allocation, and the invoice's paid status follows from those links."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts import queries as account_queries
from kuberai.accounts.schema import UNASSIGNED
from kuberai.bills.schema import Installment
from kuberai.clients import queries as client_queries
from kuberai.db.models import accounts, allocations, transactions
from kuberai.invoices import queries
from kuberai.invoices.schema import Invoice, InvoiceIn
from kuberai.transactions import service as transaction_service
from kuberai.transactions.schema import ManualTransactionIn
from kuberai.transactions.settlement import linkable, outstanding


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
        paid_date=data["paid_date"], account=data["account"], notes=data["notes"], created_at=data["created_at"], paid_amount=data["paid_amount"],
        outstanding=outstanding(data["status"], data["amount"], data["tds_amount"], data["paid_amount"]),
        linkable=linkable(data["status"], data["amount"], data["tds_amount"], data["paid_amount"]),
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

    try:
        invoice_id = await queries.insert_invoice(
            session,
            {
                "client_id": body.client_id, "invoice_number": number,
                "issue_date": body.issue_date, "due_date": body.due_date, "category": body.category,
                "amount": _dec(body.amount), "gst_amount": _dec(body.gst_amount), "tds_amount": _dec(body.tds_amount),
                "currency": body.currency, "status": status, "notes": body.notes,
            },
        )
    except IntegrityError as exc:
        raise ValueError(f"Invoice number {number!r} already exists") from exc

    return invoice_id


async def _receiving_account(session: AsyncSession, chosen: str | None) -> str:
    if chosen and chosen.strip():
        return chosen.strip()
    names = [a["name"] for a in await account_queries.fetch_accounts(session)]
    return names[0] if len(names) == 1 else UNASSIGNED


async def set_status(
    session: AsyncSession, invoice_id: str, status: str, paid_date: date | None, account: str | None
) -> None:
    invoice = await queries.fetch_invoice(session, invoice_id)
    if invoice is None:
        raise ValueError("Invoice not found")
    if status != "paid" and invoice["paid_amount"]:
        raise ValueError("This invoice has linked payments. Delete those transactions first.")

    if status == "paid":
        # Paying records the money: a credit for what is still open, linked to this invoice.
        if invoice["status"] == "paid":
            return
        room = linkable(invoice["status"], invoice["amount"], invoice["tds_amount"], invoice["paid_amount"])
        if room <= 0:
            raise ValueError("Nothing left to pay on this invoice")
        await transaction_service.add_manual(session, ManualTransactionIn(
            date=paid_date or date.today(), direction="credit", amount=room,
            account=await _receiving_account(session, account), party=invoice["client_name"],
            category=invoice["category"], reference=invoice["invoice_number"],
            description=f"Payment for {invoice['invoice_number']}", invoice_id=invoice_id,
        ))
        return

    values: dict = {"status": status, "paid_date": None, "account": None}
    if status == "due":
        values["status"] = _derived_status(invoice["due_date"], date.today())
    await queries.update_invoice(session, invoice_id, **values)


async def refresh_overdue(session: AsyncSession) -> None:
    """Flip any invoice still 'due' past its due date to 'overdue'. Called on
    every list so status is correct on read, without a background job —
    the same recompute-on-read idea as metrics.snapshots."""
    today = date.today()
    for r in await queries.fetch_invoices(session):
        if r["status"] == "due" and date.fromisoformat(r["due_date"]) < today:
            await queries.update_invoice(session, r["id"], status="overdue")


async def record_payment(
    session: AsyncSession, invoice_id: str, date_: date, amount: float,
    account: str, tds_amount: float | None, reference: str | None, notes: str | None,
) -> None:
    """Record a (possibly partial) receipt against an invoice: makes a credit record and links it."""
    invoice = await queries.fetch_invoice(session, invoice_id)
    if invoice is None:
        raise ValueError("Invoice not found")
    if invoice["status"] == "cancelled":
        raise ValueError("That invoice is cancelled")
    room = linkable(invoice["status"], invoice["amount"], invoice["tds_amount"], invoice["paid_amount"])
    if amount > room + 0.005:
        raise ValueError(f"Receipt of {amount:,.2f} exceeds the outstanding {room:,.2f}")
    await transaction_service.add_manual(session, ManualTransactionIn(
        date=date_, direction="credit", amount=amount,
        account=(account or "").strip() or await _receiving_account(session, None),
        party=invoice["client_name"], category=invoice["category"],
        reference=reference or invoice["invoice_number"],
        tds_amount=tds_amount,
        description=notes or f"Payment for {invoice['invoice_number']}",
        invoice_id=invoice_id,
    ))


async def list_installments(session: AsyncSession, invoice_id: str) -> list[Installment]:
    rows = (await session.execute(
        select(
            transactions.c.id, transactions.c.date, transactions.c.amount, transactions.c.reference,
            transactions.c.notes, transactions.c.tds_amount, accounts.c.name.label("account_name"),
            allocations.c.amount.label("allocation_amount"),
        )
        .select_from(allocations.join(transactions, transactions.c.id == allocations.c.transaction_id)
                     .join(accounts, accounts.c.id == transactions.c.account_id))
        .where(allocations.c.invoice_id == invoice_id)
        .order_by(transactions.c.date, transactions.c.created_at)
    )).mappings().all()
    return [
        Installment(
            transaction_id=str(r["id"]), allocation_amount=float(r["allocation_amount"]),
            date=r["date"],
            direction="credit" if float(r["amount"]) > 0 else "debit",
            full_amount=abs(float(r["amount"])),
            tds_amount=None if r["tds_amount"] is None else float(r["tds_amount"]),
            account=r["account_name"], reference=r["reference"], notes=r["notes"],
        ) for r in rows
    ]

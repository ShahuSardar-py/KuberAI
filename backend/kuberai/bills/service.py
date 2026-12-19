"""Create/transition bills. Mirror of invoices.service for money-out.

A bill is a document (what the vendor billed us). Money paid against it is a debit in the records list,
linked by an allocation, and the bill's paid status follows from those links.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts import queries as account_queries
from kuberai.accounts.schema import UNASSIGNED
from kuberai.bills import queries
from kuberai.bills.schema import Bill, BillIn, BillPaymentIn, Installment
from kuberai.clients import queries as client_queries
from kuberai.db.models import accounts, allocations, transactions
from kuberai.transactions import service as transaction_service
from kuberai.transactions.schema import ManualTransactionIn
from kuberai.transactions.settlement import linkable, outstanding


def _derived_status(due_date: str, as_of: date) -> str:
    return "overdue" if date.fromisoformat(due_date) < as_of else "due"


def _dec(v: float | None) -> Decimal | None:
    return Decimal(str(v)) if v is not None else None


def _row_from(data: dict) -> Bill:
    return Bill(
        id=data["id"], party_id=data["party_id"], party_name=data["party_name"],
        bill_number=data["bill_number"], issue_date=data["issue_date"], due_date=data["due_date"],
        category=data["category"], amount=data["amount"], gst_amount=data["gst_amount"],
        tds_amount=data["tds_amount"], itc_eligible=data["itc_eligible"], currency=data["currency"],
        status=data["status"], paid_date=data["paid_date"], account=data["account"],
        notes=data["notes"], created_at=data["created_at"], paid_amount=data["paid_amount"],
        outstanding=outstanding(data["status"], data["amount"], data["tds_amount"], data["paid_amount"]),
        linkable=linkable(data["status"], data["amount"], data["tds_amount"], data["paid_amount"]),
    )


async def list_bills(session: AsyncSession) -> list[Bill]:
    return [_row_from(r) for r in await queries.fetch_bills(session)]


async def create_bill(session: AsyncSession, body: BillIn) -> str:
    vendor = await client_queries.fetch_client(session, body.party_id)
    if vendor is None:
        raise ValueError("Vendor not found")

    status = _derived_status(body.due_date.isoformat(), date.today())
    try:
        return await queries.insert_bill(session, {
            "party_id": body.party_id, "bill_number": body.bill_number,
            "issue_date": body.issue_date, "due_date": body.due_date, "category": body.category,
            "amount": _dec(body.amount), "gst_amount": _dec(body.gst_amount),
            "tds_amount": _dec(body.tds_amount), "itc_eligible": body.itc_eligible,
            "currency": body.currency, "status": status, "notes": body.notes,
        })
    except IntegrityError as exc:
        raise ValueError(
            f"A bill numbered {body.bill_number!r} already exists for this vendor") from exc


async def _paying_account(session: AsyncSession, chosen: str | None) -> str:
    if chosen and chosen.strip():
        return chosen.strip()
    names = [a["name"] for a in await account_queries.fetch_accounts(session)]
    return names[0] if len(names) == 1 else UNASSIGNED


async def set_status(
    session: AsyncSession, bill_id: str, status: str, paid_date: date | None, account: str | None,
) -> None:
    bill = await queries.fetch_bill(session, bill_id)
    if bill is None:
        raise ValueError("Bill not found")
    if status != "paid" and bill["paid_amount"]:
        raise ValueError("This bill has linked payments. Delete those transactions first.")

    if status == "paid":
        if bill["status"] == "paid":
            return
        room = linkable(bill["status"], bill["amount"], bill["tds_amount"], bill["paid_amount"])
        if room <= 0:
            raise ValueError("Nothing left to pay on this bill")
        await transaction_service.add_manual(session, ManualTransactionIn(
            date=paid_date or date.today(), direction="debit", amount=room,
            account=await _paying_account(session, account), party=bill["party_name"],
            category=bill["category"], reference=bill["bill_number"],
            description=f"Payment for {bill['bill_number']}", bill_id=bill_id,
        ))
        return

    values: dict = {"status": status, "paid_date": None, "account": None}
    if status == "due":
        values["status"] = _derived_status(bill["due_date"], date.today())
    await queries.update_bill(session, bill_id, **values)


async def record_payment(session: AsyncSession, bill_id: str, body: BillPaymentIn) -> None:
    """Record a (possibly partial) payment against a bill: makes a debit record and links it."""
    bill = await queries.fetch_bill(session, bill_id)
    if bill is None:
        raise ValueError("Bill not found")
    if bill["status"] == "cancelled":
        raise ValueError("That bill is cancelled")
    room = linkable(bill["status"], bill["amount"], bill["tds_amount"], bill["paid_amount"])
    if body.amount > room + 0.005:
        raise ValueError(f"Payment of {body.amount:,.2f} exceeds the outstanding {room:,.2f}")
    await transaction_service.add_manual(session, ManualTransactionIn(
        date=body.date, direction="debit", amount=body.amount, account=body.account,
        party=bill["party_name"], category=bill["category"],
        reference=body.reference or bill["bill_number"],
        tds_amount=body.tds_amount,
        description=body.notes or f"Payment for {bill['bill_number']}",
        bill_id=bill_id,
    ))


async def refresh_overdue(session: AsyncSession) -> None:
    today = date.today()
    for r in await queries.fetch_bills(session):
        if r["status"] == "due" and date.fromisoformat(r["due_date"]) < today:
            await queries.update_bill(session, r["id"], status="overdue")


async def list_installments(session: AsyncSession, bill_id: str) -> list[Installment]:
    """Transactions linked to this bill, for the detail popup."""
    rows = (await session.execute(
        select(
            transactions.c.id, transactions.c.date, transactions.c.amount, transactions.c.reference,
            transactions.c.notes, transactions.c.tds_amount, accounts.c.name.label("account_name"),
            allocations.c.amount.label("allocation_amount"),
        )
        .select_from(allocations.join(transactions, transactions.c.id == allocations.c.transaction_id)
                     .join(accounts, accounts.c.id == transactions.c.account_id))
        .where(allocations.c.bill_id == bill_id)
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

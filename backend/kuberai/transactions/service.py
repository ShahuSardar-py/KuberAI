"""Record transactions, import statements, and link payments to invoices."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts import queries as account_queries
from kuberai.accounts.schema import UNASSIGNED
from kuberai.db.models import (
    accounts,
    allocations,
    bills,
    categories,
    clients,
    invoices,
    raw_rows,
    transactions,
)
from kuberai.transactions.schema import ManualTransactionIn, Transaction
from kuberai.transactions.settlement import linkable, net_due

SOURCE = "bank_statement"  # raw_rows.source for every uploaded record row
MERGE_WINDOW = timedelta(days=5)  # a manual entry and its bank line may be days apart


async def _account_id(session: AsyncSession, name: str, create: bool) -> uuid.UUID | None:
    name = name.strip()
    if create:
        await account_queries.ensure_accounts(session, {name})
    return (await session.execute(select(accounts.c.id).where(accounts.c.name == name))).scalar()


async def _category_id(session: AsyncSession, name: str | None) -> uuid.UUID | None:
    name = (name or "").strip()
    if not name:
        return None
    await session.execute(pg_insert(categories).values(id=uuid.uuid4(), name=name).on_conflict_do_nothing())
    return (await session.execute(select(categories.c.id).where(categories.c.name == name))).scalar_one()


async def _paid_on(session: AsyncSession, invoice_id) -> float:
    total = select(func.coalesce(func.sum(allocations.c.amount), 0))
    return float((await session.execute(total.where(allocations.c.invoice_id == invoice_id))).scalar_one())


async def _set_invoice(session: AsyncSession, invoice, **values) -> None:
    await session.execute(invoices.update().where(invoices.c.id == invoice["id"]).values(**values))


async def _invoice(session: AsyncSession, invoice_id) -> dict:
    row = (await session.execute(
        select(invoices).where(invoices.c.id == invoice_id).with_for_update()
    )).mappings().first()
    if row is None:
        raise ValueError("Invoice not found")
    return dict(row)


async def link_invoice(session: AsyncSession, transaction_id, invoice_id: str) -> None:
    """Allocate a credit to an invoice; the invoice's status follows."""
    txn = (await session.execute(
        select(transactions, accounts.c.name.label("account_name"))
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .where(transactions.c.id == transaction_id)
    )).mappings().first()
    if txn is None:
        raise ValueError("Transaction not found")
    if txn["amount"] <= 0:
        raise ValueError("Only money received (credit) can be linked to an invoice")
    invoice = await _invoice(session, invoice_id)
    if invoice["status"] == "cancelled":
        raise ValueError("That invoice is cancelled")

    used = (await session.execute(
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.transaction_id == txn["id"])
    )).scalar_one()
    tds = float(invoice["tds_amount"] or 0)
    paid = await _paid_on(session, invoice["id"])
    room = linkable(invoice["status"], float(invoice["amount"]), tds, paid)
    amount = min(round(float(txn["amount"] - used), 2), room)
    if amount <= 0:
        raise ValueError("Nothing left to link: the invoice is settled or the payment is used up")

    await session.execute(allocations.insert().values(
        id=uuid.uuid4(), transaction_id=txn["id"], invoice_id=invoice["id"],
        amount=Decimal(str(amount)),
    ))
    await session.execute(
        transactions.update().where(transactions.c.id == txn["id"]).values(party_id=invoice["client_id"])
    )
    if not txn["party"]:
        name = (await session.execute(
            select(clients.c.name).where(clients.c.id == invoice["client_id"]))).scalar()
        await session.execute(transactions.update().where(transactions.c.id == txn["id"]).values(party=name))
    fully = paid + amount >= net_due(float(invoice["amount"]), tds) - 0.005
    if fully and invoice["status"] != "paid":
        await _set_invoice(session, invoice, status="paid", paid_date=txn["date"],
                           account=txn["account_name"])


async def _bill(session: AsyncSession, bill_id) -> dict:
    row = (await session.execute(select(bills).where(bills.c.id == bill_id))).mappings().first()
    if row is None:
        raise ValueError("Bill not found")
    return dict(row)


async def _set_bill(session: AsyncSession, bill, **values) -> None:
    await session.execute(bills.update().where(bills.c.id == bill["id"]).values(**values))


async def _paid_on_bill(session: AsyncSession, bill_id) -> float:
    return float((await session.execute(
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.bill_id == bill_id)
    )).scalar_one())


async def link_bill(session: AsyncSession, transaction_id, bill_id: str) -> None:
    """Allocate a debit to a vendor bill; the bill's status follows."""
    txn = (await session.execute(
        select(transactions, accounts.c.name.label("account_name"))
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .where(transactions.c.id == transaction_id)
    )).mappings().first()
    if txn is None:
        raise ValueError("Transaction not found")
    if txn["amount"] >= 0:
        raise ValueError("Only money paid (debit) can be linked to a vendor bill")
    bill = await _bill(session, bill_id)
    if bill["status"] == "cancelled":
        raise ValueError("That bill is cancelled")

    used = (await session.execute(
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.transaction_id == txn["id"])
    )).scalar_one()
    tds = float(bill["tds_amount"] or 0)
    paid = await _paid_on_bill(session, bill["id"])
    room = linkable(bill["status"], float(bill["amount"]), tds, paid)
    amount = min(round(float(abs(txn["amount"]) - used), 2), room)
    if amount <= 0:
        raise ValueError("Nothing left to link: the bill is settled or the payment is used up")

    await session.execute(allocations.insert().values(
        id=uuid.uuid4(), transaction_id=txn["id"], bill_id=bill["id"],
        amount=Decimal(str(amount)),
    ))
    await session.execute(
        transactions.update().where(transactions.c.id == txn["id"]).values(party_id=bill["party_id"])
    )
    if not txn["party"]:
        name = (await session.execute(
            select(clients.c.name).where(clients.c.id == bill["party_id"]))).scalar()
        await session.execute(transactions.update().where(transactions.c.id == txn["id"]).values(party=name))
    fully = paid + amount >= net_due(float(bill["amount"]), tds) - 0.005
    if fully and bill["status"] != "paid":
        await _set_bill(session, bill, status="paid", paid_date=txn["date"],
                        account=txn["account_name"])


async def _client_id(session: AsyncSession, name: str | None):
    """An existing client with this name (any case), so typed names join up with Receivables."""
    if not name:
        return None
    return (await session.execute(
        select(clients.c.id).where(func.lower(clients.c.name) == name.strip().lower()).limit(1)
    )).scalar()


async def add_manual(session: AsyncSession, body: ManualTransactionIn) -> None:
    if body.invoice_id and body.direction != "credit":
        raise ValueError("Only money received (credit) can be linked to an invoice")
    if body.bill_id and body.direction != "debit":
        raise ValueError("Only money paid (debit) can be linked to a vendor bill")
    signed = Decimal(str(body.amount)) * (1 if body.direction == "credit" else -1)
    party = (body.party or "").strip() or None
    txn_id = uuid.uuid4()
    await session.execute(transactions.insert().values(
        id=txn_id, account_id=await _account_id(session, body.account, create=True),
        date=body.date, amount=signed, notes=body.description.strip() or None, party=party,
        party_id=await _client_id(session, party),
        category_id=await _category_id(session, body.category), reference=body.reference,
        gst_amount=None if body.gst_amount is None else Decimal(str(body.gst_amount)),
        tds_amount=None if body.tds_amount is None else Decimal(str(body.tds_amount)),
        origin="manual",
    ))
    if body.invoice_id:
        await link_invoice(session, txn_id, body.invoice_id)
    if body.bill_id:
        await link_bill(session, txn_id, body.bill_id)


async def delete_transaction(session: AsyncSession, transaction_id: str) -> None:
    """Remove a record; an invoice it had settled goes back to due/overdue."""
    found = (await session.execute(
        select(transactions.c.id).where(transactions.c.id == transaction_id)
    )).scalar()
    if found is None:
        raise ValueError("Record not found")
    linked = (await session.execute(
        select(allocations.c.invoice_id, allocations.c.amount)
        .where(allocations.c.transaction_id == transaction_id)
    )).all()
    before = {inv: await _paid_on(session, inv) for inv, _ in linked}
    await session.execute(transactions.delete().where(transactions.c.id == transaction_id))
    for inv_id, paid_before in before.items():
        invoice = await _invoice(session, inv_id)
        needed = net_due(float(invoice["amount"]), float(invoice["tds_amount"] or 0)) - 0.005
        if invoice["status"] == "paid" and paid_before >= needed > await _paid_on(session, inv_id):
            status = "overdue" if invoice["due_date"] < date.today() else "due"
            await _set_invoice(session, invoice, status=status, paid_date=None, account=None)


async def list_transactions(session: AsyncSession) -> list[Transaction]:
    rows = (await session.execute(
        select(transactions, accounts.c.name.label("account_name"),
               categories.c.name.label("category_name"), clients.c.name.label("client_name"))
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .outerjoin(categories, categories.c.id == transactions.c.category_id)
        .outerjoin(clients, clients.c.id == transactions.c.party_id)
        .order_by(transactions.c.date.desc(), transactions.c.created_at.desc())
    )).mappings().all()
    inv_links: dict = {}
    for txn_id, number, amount in (await session.execute(
        select(allocations.c.transaction_id, invoices.c.invoice_number, allocations.c.amount)
        .join(invoices, invoices.c.id == allocations.c.invoice_id)
    )).all():
        inv_links.setdefault(txn_id, []).append((number, float(amount)))
    bill_links: dict = {}
    for txn_id, number, amount in (await session.execute(
        select(allocations.c.transaction_id, bills.c.bill_number, allocations.c.amount)
        .join(bills, bills.c.id == allocations.c.bill_id)
    )).all():
        bill_links.setdefault(txn_id, []).append((number, float(amount)))
    return [
        Transaction(
            id=str(r["id"]), date=r["date"], amount=float(r["amount"]), account=r["account_name"],
            party=r["party"] or r["client_name"], notes=r["notes"] or r["description"],
            category=r["category_name"], reference=r["reference"],
            gst_amount=None if r["gst_amount"] is None else float(r["gst_amount"]),
            tds_amount=None if r["tds_amount"] is None else float(r["tds_amount"]),
            origin=r["origin"],
            invoices=[n for n, _ in inv_links.get(r["id"], [])],
            bills=[n for n, _ in bill_links.get(r["id"], [])],
            unlinked=round(abs(float(r["amount"]))
                           - sum(a for _, a in inv_links.get(r["id"], []))
                           - sum(a for _, a in bill_links.get(r["id"], [])), 2),
        )
        for r in rows
    ]


# --- uploads -----------------------------------------------------------------

@dataclass
class ImportResult:
    added: int = 0
    merged: int = 0
    duplicates: int = 0


def _row_hash(account: str, signed: Decimal, data: dict, occurrence: int) -> str:
    """Identifies an uploaded line. The occurrence number keeps two identical
    payments in one file apart; the account keeps the same line in two accounts apart."""
    key = "|".join(str(x) for x in (
        account.strip().lower(), data["date"], f"{signed:.2f}", (data.get("notes") or "").lower(),
        (data.get("reference") or "").lower(), data.get("balance") or "", (data.get("party") or "").lower(),
        occurrence,
    ))
    return hashlib.sha256(key.encode()).hexdigest()[:32]


async def import_records(
    session: AsyncSession, rows: list[tuple[dict, dict[str, str]]], default_account: str,
    filename: str | None,
) -> ImportResult:
    """Insert validated rows. A line already imported is skipped; a line matching
    a hand-typed entry (same account and amount, within a few days) confirms that
    entry instead of adding a second one."""
    result = ImportResult()
    batch = uuid.uuid4()
    live = set((await session.execute(
        select(raw_rows.c.row_hash).join(transactions, transactions.c.raw_row_id == raw_rows.c.id)
        .where(raw_rows.c.source == SOURCE)
    )).scalars())
    every = set((await session.execute(
        select(raw_rows.c.row_hash).where(raw_rows.c.source == SOURCE))).scalars())
    manual = list((await session.execute(
        select(transactions.c.id, transactions.c.account_id, transactions.c.date, transactions.c.amount)
        .where(transactions.c.origin == "manual")
    )).all())
    seen: dict[tuple, int] = {}

    for number, (data, raw) in enumerate(rows, start=1):
        account = (data.get("account") or default_account or UNASSIGNED).strip()
        signed = Decimal(data["amount"]) * (1 if data["direction"] == "credit" else -1)
        occurrence_key = (account.lower(), data["date"], signed, data.get("notes"), data.get("reference"),
                          data.get("balance"), data.get("party"))
        seen[occurrence_key] = seen.get(occurrence_key, 0) + 1
        digest = _row_hash(account, signed, data, seen[occurrence_key])
        if digest in live:
            result.duplicates += 1
            continue
        # A deleted line may be imported again; its old raw row keeps the plain hash.
        stored = digest if digest not in every else f"{digest}{batch.hex[:8]}"
        every.add(stored)

        account_id = await _account_id(session, account, create=True)
        when = date.fromisoformat(data["date"])
        raw_id = uuid.uuid4()
        await session.execute(raw_rows.insert().values(
            id=raw_id, batch_id=batch, source=SOURCE, filename=filename, row_number=number,
            data=raw, row_hash=stored,
        ))
        match = next((m for m in manual if m.account_id == account_id and m.amount == signed
                      and abs(m.date - when) <= MERGE_WINDOW), None)
        if match:
            manual.remove(match)
            await session.execute(transactions.update().where(transactions.c.id == match.id).values(
                raw_row_id=raw_id, origin="statement", date=when,
                balance=None if not data.get("balance") else Decimal(data["balance"]),
                notes=func.coalesce(transactions.c.notes, data.get("notes")),
                reference=func.coalesce(transactions.c.reference, data.get("reference")),
                party=func.coalesce(transactions.c.party, data.get("party")),
                category_id=func.coalesce(transactions.c.category_id, await _category_id(session, data.get("category"))),
            ))
            result.merged += 1
            continue
        party = data.get("party")
        await session.execute(transactions.insert().values(
            id=uuid.uuid4(), account_id=account_id, date=when, amount=signed,
            notes=data.get("notes"), reference=data.get("reference"), party=party,
            party_id=await _client_id(session, party),
            category_id=await _category_id(session, data.get("category")),
            gst_amount=None if not data.get("gst_amount") else Decimal(data["gst_amount"]),
            tds_amount=None if not data.get("tds_amount") else Decimal(data["tds_amount"]),
            currency=data.get("currency") or "INR",
            balance=None if not data.get("balance") else Decimal(data["balance"]),
            origin="statement", raw_row_id=raw_id,
        ))
        result.added += 1
    return result

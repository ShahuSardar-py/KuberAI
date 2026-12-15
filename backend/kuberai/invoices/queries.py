"""DB fetch/insert/update for the `invoices` table, joined to `clients` for
the client's display name."""

from __future__ import annotations

import uuid
from datetime import date as date_type
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import allocations, clients, invoices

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


def _select_with_client_name():
    paid = (
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.invoice_id == invoices.c.id)
        .scalar_subquery()
    )
    return select(invoices, clients.c.name.label("client_name"), paid.label("paid_amount")).join(
        clients, clients.c.id == invoices.c.client_id
    )


async def fetch_invoices(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> list[dict]:
    stmt = (
        _select_with_client_name()
        .where(invoices.c.tenant_id == tenant_id, invoices.c.workspace_id == workspace_id)
        .order_by(invoices.c.issue_date.desc())
    )
    rows = (await session.execute(stmt)).mappings().all()
    return [_to_plain(r) for r in rows]


async def fetch_invoice(session: AsyncSession, invoice_id: str) -> dict | None:
    row = (await session.execute(_select_with_client_name().where(invoices.c.id == invoice_id))).mappings().first()
    return _to_plain(row) if row else None


async def next_invoice_number(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> str:
    count = (
        await session.execute(
            select(func.count())
            .select_from(invoices)
            .where(invoices.c.tenant_id == tenant_id, invoices.c.workspace_id == workspace_id)
        )
    ).scalar_one()
    return f"INV-{count + 1:04d}"


async def insert_invoice(
    session: AsyncSession, data: dict, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> str:
    invoice_id = uuid.uuid4()
    await session.execute(
        invoices.insert().values(id=invoice_id, tenant_id=tenant_id, workspace_id=workspace_id, **data)
    )
    return str(invoice_id)


async def update_invoice(session: AsyncSession, invoice_id: str, **values: Any) -> None:
    await session.execute(invoices.update().where(invoices.c.id == invoice_id).values(**values))

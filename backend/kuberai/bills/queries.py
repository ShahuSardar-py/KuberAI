"""DB fetch/insert/update for the `bills` table, joined to `clients` for the vendor's display name."""

from __future__ import annotations

import uuid
from datetime import date as date_type
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import allocations, bills, clients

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


def _select_with_vendor_name():
    paid = (
        select(func.coalesce(func.sum(allocations.c.amount), 0))
        .where(allocations.c.bill_id == bills.c.id)
        .scalar_subquery()
    )
    return select(bills, clients.c.name.label("party_name"), paid.label("paid_amount")).join(
        clients, clients.c.id == bills.c.party_id
    )


async def fetch_bills(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> list[dict]:
    rows = (await session.execute(
        _select_with_vendor_name()
        .where(bills.c.tenant_id == tenant_id, bills.c.workspace_id == workspace_id)
        .order_by(bills.c.issue_date.desc())
    )).mappings().all()
    return [_to_plain(r) for r in rows]


async def fetch_bill(session: AsyncSession, bill_id: str) -> dict | None:
    row = (await session.execute(_select_with_vendor_name().where(bills.c.id == bill_id))).mappings().first()
    return _to_plain(row) if row else None


async def insert_bill(
    session: AsyncSession, data: dict, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> str:
    bill_id = uuid.uuid4()
    await session.execute(
        bills.insert().values(id=bill_id, tenant_id=tenant_id, workspace_id=workspace_id, **data)
    )
    return str(bill_id)


async def update_bill(session: AsyncSession, bill_id: str, **values: Any) -> None:
    await session.execute(bills.update().where(bills.c.id == bill_id).values(**values))

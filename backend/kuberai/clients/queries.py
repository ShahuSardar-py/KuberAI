"""DB fetch/insert for the `clients` table."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import clients

DEFAULT_TENANT = "default"
DEFAULT_WORKSPACE = "default"


def _to_plain(row: Any) -> dict:
    def conv(v):
        return str(v) if hasattr(v, "hex") else v  # UUID -> str

    return {k: conv(v) for k, v in dict(row).items()}


async def fetch_clients(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> list[dict]:
    rows = (
        await session.execute(
            select(clients)
            .where(clients.c.tenant_id == tenant_id, clients.c.workspace_id == workspace_id)
            .where(clients.c.kind != "vendor")  # vendors share the table, not the client list
            .order_by(clients.c.name)
        )
    ).mappings().all()
    return [_to_plain(r) for r in rows]


async def fetch_client(session: AsyncSession, client_id: str) -> dict | None:
    row = (await session.execute(select(clients).where(clients.c.id == client_id))).mappings().first()
    return _to_plain(row) if row else None


async def insert_client(
    session: AsyncSession, data: dict, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> str:
    client_id = uuid.uuid4()
    await session.execute(
        clients.insert().values(id=client_id, tenant_id=tenant_id, workspace_id=workspace_id, **data)
    )
    return str(client_id)

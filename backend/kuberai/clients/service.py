"""Orchestration for clients — thin, since there's no derived state here."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.clients import queries
from kuberai.clients.schema import Client, ClientIn


async def list_clients(session: AsyncSession) -> list[Client]:
    rows = await queries.fetch_clients(session)
    return [Client(**r) for r in rows]


async def create_client(session: AsyncSession, body: ClientIn) -> str:
    return await queries.insert_client(session, body.model_dump())

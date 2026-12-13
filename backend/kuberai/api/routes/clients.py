"""Clients: the customers invoices are billed to."""

from __future__ import annotations

from fastapi import APIRouter

from kuberai.clients.schema import Client, ClientIn
from kuberai.clients.service import create_client, list_clients
from kuberai.db.engine import get_sessionmaker

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.get("", response_model=list[Client])
async def get_clients() -> list[Client]:
    sm = get_sessionmaker()
    async with sm() as session:
        return await list_clients(session)


@router.post("", response_model=list[Client], status_code=201)
async def post_client(body: ClientIn) -> list[Client]:
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        await create_client(session, body)
    async with sm() as session:
        return await list_clients(session)

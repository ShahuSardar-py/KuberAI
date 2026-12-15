"""Async Postgres engine for KuberAI's own data (the `kuberai` database).

`init_models()` brings the schema up to date on startup (Alembic, see migrate.py).
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from kuberai.config import get_settings


def _async_url(url: str) -> str:
    """Normalize a plain postgresql:// URL to the asyncpg driver."""
    if url.startswith("postgresql+"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


@lru_cache
def get_engine() -> AsyncEngine:
    s = get_settings()
    if not s.database_url:
        raise RuntimeError("KUBER_DATABASE_URL is not set")
    return create_async_engine(_async_url(s.database_url), pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> async_sessionmaker:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def init_models() -> None:
    from kuberai.db.migrate import upgrade
    from kuberai.ledger.query import ensure_ledger_role

    async with get_engine().begin() as conn:
        await conn.run_sync(upgrade)
        await ensure_ledger_role(conn)

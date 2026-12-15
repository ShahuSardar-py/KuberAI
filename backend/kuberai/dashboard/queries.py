"""DB fetch/insert/deactivate for the `dashboard_widgets` table."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import categories, dashboard_widgets, transactions

DEFAULT_TENANT = "default"
DEFAULT_WORKSPACE = "default"


def _to_plain(row: Any) -> dict:
    return dict(row)


async def fetch_active_widgets(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE
) -> list[dict]:
    rows = (
        await session.execute(
            select(dashboard_widgets)
            .where(
                dashboard_widgets.c.tenant_id == tenant_id,
                dashboard_widgets.c.workspace_id == workspace_id,
                dashboard_widgets.c.is_active.is_(True),
            )
            .order_by(dashboard_widgets.c.created_at)
        )
    ).mappings().all()
    return [_to_plain(r) for r in rows]


async def insert_widget_if_absent(
    session: AsyncSession, widget_id: str, kind: str, title: str, chart_type: str | None,
    source: str, params: dict, reason: str,
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> bool:
    """Returns True if a new row was inserted, False if one with this id already existed."""
    stmt = pg_insert(dashboard_widgets).values(
        id=widget_id, tenant_id=tenant_id, workspace_id=workspace_id, kind=kind, title=title,
        chart_type=chart_type, source=source, params=params, reason=reason,
    )
    stmt = stmt.on_conflict_do_nothing(index_elements=["id"]).returning(dashboard_widgets.c.id)
    result = (await session.execute(stmt)).scalar_one_or_none()
    return result is not None


async def upsert_widget_active(
    session: AsyncSession, widget_id: str, kind: str, title: str, chart_type: str | None,
    source: str, params: dict, reason: str,
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> bool:
    """Like `insert_widget_if_absent`, but a user's explicit request should
    bring back a widget they'd dismissed earlier — so on conflict this
    reactivates it (and refreshes its reason) instead of leaving it alone.
    Returns True if the row was newly inserted, False if it already existed
    (including a reactivated one)."""
    inserted = await insert_widget_if_absent(
        session, widget_id, kind, title, chart_type, source, params, reason, tenant_id, workspace_id
    )
    if not inserted:
        await session.execute(
            dashboard_widgets.update()
            .where(dashboard_widgets.c.id == widget_id)
            .values(is_active=True, reason=reason)
        )
    return inserted


async def deactivate_widget(session: AsyncSession, widget_id: str) -> bool:
    result = await session.execute(
        dashboard_widgets.update().where(dashboard_widgets.c.id == widget_id).values(is_active=False)
    )
    return result.rowcount > 0


async def fetch_widget(session: AsyncSession, widget_id: str) -> dict | None:
    row = (
        await session.execute(select(dashboard_widgets).where(dashboard_widgets.c.id == widget_id))
    ).mappings().first()
    return _to_plain(row) if row else None


async def fetch_known_categories(session: AsyncSession) -> list[str]:
    """Distinct spend categories ever seen (debits) — the pool a manual
    'ADD PANEL <text>' command or the 'Suggest panels' button matches
    against or picks from."""
    rows = (
        await session.execute(
            select(categories.c.name)
            .join(transactions, transactions.c.category_id == categories.c.id)
            .where(transactions.c.amount < 0)
            .distinct()
        )
    ).scalars().all()
    return list(rows)

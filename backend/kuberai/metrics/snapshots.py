"""The cache in front of store.py, backed by `metric_snapshots`.

Freshness is decided without touching the records at all — that's the
point of caching:

    1. no snapshot row                  -> stale, compute
    2. snapshot.script_version mismatch -> stale, compute   (a bug fix in store.py
                                                               invalidates everything)
    3. snapshot.is_stale == True        -> stale, compute   (set by invalidate_all()
                                                               after ingestion)
    4. otherwise                        -> fresh, return the cached value

`input_hash` is written on every compute for lineage/audit (and a future
background job could use it to catch a missed invalidation), but it is
deliberately NOT re-checked on every read — doing so would mean re-fetching
the source rows on every request, which defeats the cache.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts.service import total_balance
from kuberai.db.engine import get_sessionmaker
from kuberai.db.models import metric_snapshot_sources, metric_snapshots
from kuberai.db.models import settings as settings_table
from kuberai.metrics import queries, store
from kuberai.metrics.schema import SCRIPT_VERSION, DashboardMetrics
from kuberai.settings.fiscal import financial_year

DEFAULT_TENANT = "default"
DEFAULT_WORKSPACE = "default"

# metric_key -> the function that computes it, and what row scope it needs.
# Each entry: (compute_fn, fetch_fn) where fetch_fn(session, period) -> rows.
METRIC_KEYS = ("kpis", "cashflow_trend", "spend_by_category", "receivables_aging")


async def _fetch_rows_for(session: AsyncSession, metric_key: str, period: str) -> list[dict]:
    if metric_key == "kpis":
        return await queries.fetch_all_rows(session)
    if metric_key == "cashflow_trend":
        keys = store.month_range(period, 12)
        start = f"{keys[0]}-01"
        end_year, end_month = (int(x) for x in period.split("-"))
        end_exclusive = f"{end_year + 1}-01-01" if end_month == 12 else f"{end_year}-{end_month + 1:02d}-01"
        return await queries.fetch_rows_in_range(session, start, end_exclusive)
    if metric_key == "spend_by_category":
        last = store.prev_month(period)
        start = f"{last}-01"
        end_year, end_month = (int(x) for x in period.split("-"))
        end_exclusive = f"{end_year + 1}-01-01" if end_month == 12 else f"{end_year}-{end_month + 1:02d}-01"
        return await queries.fetch_rows_in_range(session, start, end_exclusive)
    if metric_key == "receivables_aging":
        return await queries.fetch_invoice_rows(session)
    raise ValueError(f"unknown metric_key: {metric_key}")


async def _fy_start(session: AsyncSession, period: str) -> str:
    """First day of the financial year that contains the period's month, from Settings."""
    month = (await session.execute(select(settings_table.c.fy_start_month))).scalar() or 4
    year, m = (int(x) for x in period.split("-"))
    return financial_year(date(year, m, 1), month)[1].isoformat()


def _compute(
    metric_key: str, rows: list[dict], period: str, cash_position: float = 0.0,
    invoice_rows: list[dict] | None = None, fy_start: str | None = None,
):
    if metric_key == "kpis":
        return store.compute_kpis(rows, invoice_rows or [], period, cash_position, fy_start)
    if metric_key == "cashflow_trend":
        return store.compute_cashflow_trend(rows, period)
    if metric_key == "spend_by_category":
        return store.compute_spend_by_category(rows, period)
    if metric_key == "receivables_aging":
        return store.compute_receivables_aging(rows, date.fromisoformat(period.removeprefix("asof:")))
    raise ValueError(f"unknown metric_key: {metric_key}")


async def _recompute_and_save(
    session: AsyncSession, metric_key: str, period: str,
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> tuple[dict, datetime]:
    rows = await _fetch_rows_for(session, metric_key, period)
    cash_position = await total_balance(session) if metric_key == "kpis" else 0.0
    invoice_rows = await queries.fetch_invoice_rows(session) if metric_key == "kpis" else None
    fy_start = await _fy_start(session, period) if metric_key == "kpis" else None
    result = _compute(metric_key, rows, period, cash_position, invoice_rows, fy_start)
    computed_at = datetime.now(UTC)

    stmt = pg_insert(metric_snapshots).values(
        tenant_id=tenant_id, workspace_id=workspace_id, metric_key=metric_key, period=period,
        value=result.value, script_version=SCRIPT_VERSION, input_hash=result.input_hash,
        computed_at=computed_at, is_stale=False,
    )
    stmt = stmt.on_conflict_do_update(
        constraint="uq_metric_snapshot_scope",
        set_={
            "value": stmt.excluded.value, "script_version": stmt.excluded.script_version,
            "input_hash": stmt.excluded.input_hash, "computed_at": stmt.excluded.computed_at,
            "is_stale": False,
        },
    ).returning(metric_snapshots.c.id)
    snapshot_id = (await session.execute(stmt)).scalar_one()

    await session.execute(
        metric_snapshot_sources.delete().where(metric_snapshot_sources.c.snapshot_id == snapshot_id)
    )
    if result.record_ids:
        await session.execute(
            metric_snapshot_sources.insert(),
            [{"snapshot_id": snapshot_id, "transaction_id": rid} for rid in set(result.record_ids)],
        )
    return result.value, computed_at


async def get_or_compute(
    session: AsyncSession, metric_key: str, period: str,
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> tuple[dict, datetime]:
    row = (
        await session.execute(
            select(metric_snapshots).where(
                metric_snapshots.c.tenant_id == tenant_id,
                metric_snapshots.c.workspace_id == workspace_id,
                metric_snapshots.c.metric_key == metric_key,
                metric_snapshots.c.period == period,
            )
        )
    ).mappings().first()

    fresh = row is not None and not row["is_stale"] and row["script_version"] == SCRIPT_VERSION
    if fresh:
        return row["value"], row["computed_at"]
    return await _recompute_and_save(session, metric_key, period, tenant_id, workspace_id)


async def invalidate_all(
    session: AsyncSession, tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE,
) -> None:
    """Mark every snapshot stale. Called after ingestion as a safety net; the
    eager recompute in recompute_dashboard() usually beats the next read to it."""
    await session.execute(
        update(metric_snapshots)
        .where(metric_snapshots.c.tenant_id == tenant_id, metric_snapshots.c.workspace_id == workspace_id)
        .values(is_stale=True)
    )


def _current_periods(today: date) -> dict[str, str]:
    month = f"{today.year}-{today.month:02d}"
    return {
        "kpis": month, "cashflow_trend": month, "spend_by_category": month,
        "receivables_aging": f"asof:{today.isoformat()}",
    }


async def recompute_dashboard(session: AsyncSession, today: date | None = None) -> None:
    """Eager recompute of every dashboard metric for the current period — called
    right after an ingestion commit so the dashboard is fresh immediately,
    rather than waiting for the next GET to hit the lazy path.

    Also the trigger point for "the agent adds a chart when a new spend
    category appears": spend_by_category already flags which categories are
    new, so this is where that becomes a persisted dashboard widget."""
    periods = _current_periods(today or date.today())
    results = {}
    for key in METRIC_KEYS:
        value, _computed_at = await _recompute_and_save(session, key, periods[key])
        results[key] = value

    new_categories = [c["name"] for c in results["spend_by_category"]["categories"] if c["is_new"]]
    if new_categories:
        from kuberai.dashboard.service import propose_category_widgets

        await propose_category_widgets(session, new_categories)


async def get_dashboard_metrics(
    tenant_id: str = DEFAULT_TENANT, workspace_id: str = DEFAULT_WORKSPACE, today: date | None = None,
) -> DashboardMetrics:
    periods = _current_periods(today or date.today())
    sm = get_sessionmaker()
    async with sm() as session, session.begin():
        results = {}
        computed_ats = []
        for key in METRIC_KEYS:
            value, computed_at = await get_or_compute(session, key, periods[key], tenant_id, workspace_id)
            results[key] = value
            computed_ats.append(computed_at)

    return DashboardMetrics(
        kpis=results["kpis"],
        cashflow_trend=results["cashflow_trend"],
        spend_by_category=results["spend_by_category"],
        receivables_aging=results["receivables_aging"],
        computed_at=min(computed_ats),  # the honest "as of": the least-fresh number shown
    )

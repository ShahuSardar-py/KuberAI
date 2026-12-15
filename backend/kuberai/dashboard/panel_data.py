"""PanelSpec -> parameterized query -> chart points."""

from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Column, Date, MetaData, Numeric, Select, String, Table, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.dashboard.spec import MAX_POINTS, PanelSpec, date_bounds

# The `ledger` view, declared only so queries can reference it. It is not in the
# shared metadata, so Alembic never tries to create it as a table.
ledger = Table(
    "ledger", MetaData(),
    Column("date", Date), Column("direction", String), Column("amount", Numeric),
    Column("party", String), Column("category", String), Column("account", String),
    Column("gst_amount", Numeric), Column("tds_amount", Numeric), Column("is_transfer", Boolean),
)

FETCH_LIMIT = 500  # groups, not rows
MEASURES = {
    "sum_amount": lambda: func.sum(ledger.c.amount),
    "count": lambda: func.count(),
    "sum_gst": lambda: func.sum(ledger.c.gst_amount),
    "sum_tds": lambda: func.sum(ledger.c.tds_amount),
}


def build_query(spec: PanelSpec, today: date) -> Select:
    groups = {
        "month": func.to_char(ledger.c.date, "YYYY-MM"),
        "category": ledger.c.category,
        "party": ledger.c.party,
        "account": ledger.c.account,
    }
    value = func.coalesce(MEASURES[spec.measure](), 0).label("value")
    label = groups.get(spec.group_by)
    query = select(label.label("label"), value) if label is not None else select(value)

    f = spec.filters
    query = query.where(ledger.c.is_transfer.is_(False))  # moving money between own accounts isn't spend
    if f.direction:
        query = query.where(ledger.c.direction.in_(f.direction))
    for column, wanted in ((ledger.c.party, f.party), (ledger.c.category, f.category)):
        if wanted:
            query = query.where(func.lower(column).contains(wanted.lower(), autoescape=True))
    start, end = date_bounds(spec, today)
    if start:
        query = query.where(ledger.c.date >= start)
    if end:
        query = query.where(ledger.c.date <= end)

    if label is None:
        return query
    # Months read left to right (newest kept if cut); everything else largest first.
    order = label.desc() if spec.group_by == "month" else value.desc()
    return query.group_by(label).order_by(order).limit(FETCH_LIMIT)


def shape(spec: PanelSpec, rows: list[tuple[str | None, float]]) -> dict:
    """Trim to what the chart can show; pie and bar fold the tail into "Other"."""
    points = [{"label": str(k) if k else "unknown", "value": float(v)} for k, v in rows]
    total = sum(p["value"] for p in points)
    keep = MAX_POINTS[spec.chart]
    if spec.group_by == "month":
        points = sorted(points[:keep], key=lambda p: p["label"])
    elif len(points) > keep:
        rest = points[keep:]
        points = points[:keep]
        if spec.chart in ("pie", "bar"):
            points.append({"label": f"Other ({len(rest)})", "value": sum(p["value"] for p in rest)})
    return {"points": points, "total": total, "unit": "count" if spec.measure == "count" else "inr"}


async def run_panel(session: AsyncSession, spec: PanelSpec) -> dict:
    result = await session.execute(build_query(spec, date.today()))
    if spec.group_by == "none":
        value = float(result.scalar_one())
        return {"points": [{"label": "Total", "value": value}], "total": value,
                "unit": "count" if spec.measure == "count" else "inr"}
    return shape(spec, [(r[0], r[1]) for r in result.all()])

"""Turns a spend category into a persisted dashboard widget — the mechanism
behind "an agent keeps extending [the dashboard]." Two triggers feed it:

1. Automatic (`propose_category_widgets`): called from
   `metrics.snapshots.recompute_dashboard` after every ingestion, for any
   category that metric already flagged as newly-seen. Zero LLM calls — the
   metric store already knows the answer, so asking a model to re-derive it
   would just be slower and less reliable.
2. Manual (`suggest`): a user-triggered "ADD PANEL <text>" command or a
   "Suggest panels" button, resolved in `suggest_from_query`/
   `suggest_top_uncovered` below. Plain-code fuzzy matching is tried first;
   the `fast` LLM role is only called if that fails to find a category — same
   philosophy as ingestion's heuristic-mapping-before-LLM-fallback. The
   button path takes no query at all, so it never calls the model: it always
   proposes the largest-spend category without a panel yet, which keeps it
   predictable for a demo.

Both triggers converge on the same deterministic widget id
(`category-spend:{slug}`), so a category proposed automatically and one later
requested by name never produce two widgets for the same thing.
"""

from __future__ import annotations

import difflib
import logging
import re
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.dashboard import queries
from kuberai.dashboard.panel_data import run_panel
from kuberai.dashboard.schema import Widget
from kuberai.dashboard.spec import PanelSpec, describe, panel_id
from kuberai.metrics import queries as metric_queries
from kuberai.metrics import store as metric_store

logger = logging.getLogger(__name__)


def _slug(category: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", category.lower())).strip("-") or "category"


def widget_id_for_category(category: str) -> str:
    return f"category-spend:{_slug(category)}"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


async def _current_period_rows(session: AsyncSession, months: int = 6) -> tuple[str, list[dict]]:
    today = date.today()
    period = f"{today.year}-{today.month:02d}"
    keys = metric_store.month_range(period, months)
    start = f"{keys[0]}-01"
    end_exclusive = f"{today.year + 1}-01-01" if today.month == 12 else f"{today.year}-{today.month + 1:02d}-01"
    rows = await metric_queries.fetch_rows_in_range(session, start, end_exclusive)
    return period, rows


async def _add_category_widget(
    session: AsyncSession, category: str, reason: str, reactivate: bool = False
) -> tuple[Widget, bool]:
    widget_id = widget_id_for_category(category)
    insert_fn = queries.upsert_widget_active if reactivate else queries.insert_widget_if_absent
    inserted = await insert_fn(
        session, widget_id, kind="chart", title=f"{category} — spend trend", chart_type="bar",
        source="category_spend_trend", params={"category": category}, reason=reason,
    )
    row = await queries.fetch_widget(session, widget_id)
    data = await _resolve_data(session, row["source"], row["params"])
    return _widget_from_row(row, data), inserted


def _widget_from_row(r: dict, data: dict) -> Widget:
    return Widget(
        id=r["id"], kind=r["kind"], title=r["title"], chart_type=r["chart_type"],
        source=r["source"], params=r["params"], reason=r["reason"] or "",
        created_at=r["created_at"], data=data,
    )


async def propose_category_widgets(session: AsyncSession, new_categories: list[str]) -> list[str]:
    """Adds a spend-trend widget for each category not already covered.
    Returns the ids actually added (idempotent — a category that already has
    one, including a dismissed one, is left alone)."""
    added = []
    for category in new_categories:
        _widget, inserted = await _add_category_widget(
            session, category, reason=f"New spend category '{category}' appeared in this month's ledger."
        )
        if inserted:
            added.append(widget_id_for_category(category))
    return added


def _fuzzy_match_category(query: str, categories: list[str]) -> str | None:
    norm_q = _norm(query)
    norm_map = {_norm(c): c for c in categories}
    if norm_q in norm_map:
        return norm_map[norm_q]
    substring_hit = next(
        (c for c in categories if norm_q in _norm(c) or _norm(c) in norm_q), None
    )
    if substring_hit:
        return substring_hit
    close = difflib.get_close_matches(norm_q, list(norm_map.keys()), n=1, cutoff=0.6)
    return norm_map[close[0]] if close else None


async def _llm_match_category(query: str, categories: list[str]) -> str | None:
    from kuberai.llm import ModelRole, acomplete

    prompt = (
        "Pick the single best-matching spend category for this request, or reply "
        "NONE if nothing fits well. Reply with ONLY the category text, exactly as "
        f"given, no prose.\n\nRequest: {query!r}\nCategories: {categories}"
    )
    text = (await acomplete([{"role": "user", "content": prompt}], role=ModelRole.FAST)).strip()
    return text if text in categories else None


async def suggest_from_query(session: AsyncSession, query: str) -> tuple[Widget | None, str]:
    """Resolves a free-text request (e.g. 'spend on legal') to a known
    category and adds its widget. Returns (widget_or_None, message)."""
    categories = await queries.fetch_known_categories(session)
    if not categories:
        return None, "No spend categories in the ledger yet — ingest some records first."

    match = _fuzzy_match_category(query, categories)
    if not match:
        try:
            match = await _llm_match_category(query, categories)
        except Exception:
            logger.warning("LLM category match failed for %r", query, exc_info=True)

    if not match:
        return None, f"No category matching {query!r} found."

    widget, inserted = await _add_category_widget(
        session, match, reason=f'Added via command: "{query}"', reactivate=True
    )
    message = f"Added: {widget.title}" if inserted else f"{match} already has a panel."
    return widget, message


async def suggest_top_uncovered(session: AsyncSession) -> tuple[Widget | None, str]:
    """No query: predictable, zero-LLM suggestion — the largest spend
    category this month that doesn't have a widget yet."""
    period, rows = await _current_period_rows(session)
    spend = metric_store.compute_spend_by_category(rows, period).value["categories"]
    active_ids = {w["id"] for w in await queries.fetch_active_widgets(session)}

    for cat in spend:  # already sorted by amount, descending
        if widget_id_for_category(cat["name"]) not in active_ids:
            widget, _inserted = await _add_category_widget(
                session, cat["name"],
                reason="Suggested: this month's largest spend category without a dedicated panel.",
                reactivate=True,
            )
            return widget, f"Added: {widget.title}"

    return None, "Nothing new to suggest — every active spend category already has a panel."


async def _resolve_data(session: AsyncSession, source: str, params: dict) -> dict:
    if source == "category_spend_trend":
        period, rows = await _current_period_rows(session)
        result = metric_store.compute_category_trend(rows, params["category"], period)
        return result.value
    if source == "panel":
        return await run_panel(session, PanelSpec.model_validate(params))
    return {}


async def preview_panel(session: AsyncSession, spec: PanelSpec) -> dict:
    """Live data for a spec without saving anything."""
    return await run_panel(session, spec)


async def pin_panel(session: AsyncSession, spec: PanelSpec) -> None:
    """"Spin on dashboard": save the spec; its data is re-queried on every load."""
    await queries.upsert_widget_active(
        session, panel_id(spec),
        kind=spec.chart if spec.chart in ("kpi", "table") else "chart",
        title=spec.title,
        chart_type=None if spec.chart in ("kpi", "table") else spec.chart,
        source="panel", params=spec.model_dump(mode="json"), reason=describe(spec),
    )


async def list_widgets(session: AsyncSession) -> list[Widget]:
    rows = await queries.fetch_active_widgets(session)
    out = []
    for r in rows:
        data = await _resolve_data(session, r["source"], r["params"])
        out.append(_widget_from_row(r, data))
    return out


async def dismiss_widget(session: AsyncSession, widget_id: str) -> bool:
    return await queries.deactivate_widget(session, widget_id)

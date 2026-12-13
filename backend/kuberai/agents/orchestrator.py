"""KuberAI, the main orchestrator: every turn starts here.

It reads the metric store and answers from those numbers itself. If a request
belongs to a specialist instead, it hands off and the specialist gets the same
data. All sums and totals are computed in code; the model only reads them.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable

from langchain_core.messages import AIMessage, SystemMessage

from kuberai.agents.specialists.base import LLMFactory, Specialist, to_agent_view
from kuberai.agents.state import KuberState
from kuberai.llm.models import ModelRole
from kuberai.metrics.schema import DashboardMetrics
from kuberai.metrics.snapshots import get_dashboard_metrics

logger = logging.getLogger(__name__)

NAME = "kuberai"
FINISH = "FINISH"
MAX_RECEIVABLE_LINES = 20
NO_DATA = "FINANCIAL DATA: unavailable right now (the metric store could not be read)."

MetricsProvider = Callable[[], Awaitable[DashboardMetrics]]


def _inr(x: float) -> str:
    return f"INR {x:,.0f}"


def format_metrics(m: DashboardMetrics) -> str:
    k = m.kpis
    runway = f"{k.runway_months} months" if k.runway_months is not None else "not burning cash this month"
    lines = [
        f"FINANCIAL DATA (as of {m.computed_at:%d %b %Y %H:%M} UTC)",
        f"Cash position: {_inr(k.cash_position)}",
        f"Net burn this month (paid out minus paid in; negative means net cash gain): {_inr(k.burn_this_month)}",
        f"Net burn last month: {_inr(k.burn_last_month)}",
        f"Runway: {runway}",
        f"Revenue invoiced this month: {_inr(k.revenue_this_month)}",
        f"Revenue invoiced last month: {_inr(k.revenue_last_month)}",
        f"Receivables outstanding (clients owe us): {_inr(k.receivables_outstanding)}",
        f"Payables outstanding (we owe): {_inr(k.payables_outstanding)}",
        "",
        "Monthly cashflow (months with activity):",
    ]
    active = [c for c in m.cashflow_trend.months if c.inflow or c.outflow]
    lines += [f"- {c.month}: in {_inr(c.inflow)}, out {_inr(c.outflow)}" for c in active] or ["- none"]

    lines += ["", "Spend by category this month:"]
    lines += [
        f"- {c.name}: {_inr(c.amount)} ({c.share_pct:.0f}%){' [new category]' if c.is_new else ''}"
        for c in m.spend_by_category.categories
    ] or ["- none"]

    rows = m.receivables_aging.rows
    overdue = [r for r in rows if r.status == "overdue" or (r.age_days or 0) > 0]
    lines += [
        "",
        f"Unpaid invoices: {len(rows)}. Overdue: {len(overdue)}, total {_inr(sum(r.amount for r in overdue))}.",
    ]
    for r in rows[:MAX_RECEIVABLE_LINES]:
        late = f", {r.age_days} days overdue" if (r.age_days or 0) > 0 else ""
        lines.append(f"- {r.party}: {_inr(r.amount)}, due {r.due_date or 'unknown'}{late}")
    if len(rows) > MAX_RECEIVABLE_LINES:
        lines.append(f"- ...and {len(rows) - MAX_RECEIVABLE_LINES} more")
    return "\n".join(lines)


def _system_prompt(specialists: list[Specialist], data: str) -> str:
    roster = "\n".join(f"- {s.name}: {s.description}" for s in specialists)
    return (
        "You are KuberAI, the finance assistant and main orchestrator for a small firm. "
        "Answer the user from the FINANCIAL DATA below. It is current, so prefer it over "
        "figures from earlier in the conversation. Be short and direct, quote exact figures, "
        "and never invent or estimate a number. If the data does not cover the question, say "
        "what is missing.\n\n"
        "Only if the request is not answerable from this data and clearly belongs to one of "
        "these specialists, reply with exactly 'HANDOFF: <name>' and nothing else:\n"
        f"{roster}\n\n{data}"
    )


def parse_handoff(text: str, valid: set[str]) -> str | None:
    match = re.match(r"\W*HANDOFF\W+([A-Za-z_]+)", text, re.IGNORECASE)
    name = match.group(1).lower() if match else None
    return name if name in valid else None


def make_orchestrator_node(
    specialists: list[Specialist], llm_factory: LLMFactory,
    metrics_provider: MetricsProvider = get_dashboard_metrics,
):
    names = {s.name for s in specialists}

    async def orchestrator(state: KuberState) -> dict:
        try:
            data = format_metrics(await metrics_provider())
        except Exception:
            logger.warning("Could not read the metric store", exc_info=True)
            data = NO_DATA
        llm = llm_factory(ModelRole.ANALYST)
        reply = await llm.ainvoke(
            [SystemMessage(content=_system_prompt(specialists, data)), *to_agent_view(state["messages"], NAME)]
        )
        target = parse_handoff(str(reply.content), names)
        if target:
            return {"next": target, "context": data}
        return {"next": FINISH, "messages": [AIMessage(content=reply.content, name=NAME)]}

    return orchestrator

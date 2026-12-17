from datetime import UTC, datetime

from langchain_core.messages import AIMessage, HumanMessage

from kuberai.agents import build_graph
from kuberai.agents.orchestrator import format_metrics, parse_handoff
from kuberai.metrics.schema import DashboardMetrics


def metrics() -> DashboardMetrics:
    return DashboardMetrics(
        kpis={
            "cash_position": 500000, "burn_this_month": 100000, "burn_last_month": 0,
            "runway_months": 5.0, "revenue_this_month": 0, "revenue_last_month": 0,
            "receivables_outstanding": 30000, "expenses_this_month": 100000, "expenses_last_month": 0,
            "fy_revenue": 0, "fy_expenses": 100000, "gst_output": 0, "gst_input": 0, "gst_net_payable": 0,
        },
        cashflow_trend={"months": [{"month": "2026-12", "inflow": 0, "outflow": 100000}]},
        spend_by_category={"categories": [
            {"name": "Cloud", "amount": 100000, "share_pct": 100, "is_new": True},
        ]},
        receivables_aging={"rows": [
            {"party": "Acme", "due_date": "2026-12-01", "amount": 20000, "status": "due", "age_days": 12},
            {"party": "Zen", "due_date": "2026-12-30", "amount": 10000, "status": "due", "age_days": -17},
        ], "overdue_total": 20000, "overdue_count": 1},
        computed_at=datetime(2026, 12, 13, tzinfo=UTC),
    )


async def provide():
    return metrics()


async def ask(llms, question, provider=provide):
    graph = build_graph(llm_factory=llms, metrics_provider=provider)
    out = await graph.ainvoke({"messages": [HumanMessage(question)]})
    return [(m.name, m.content) for m in out["messages"] if isinstance(m, AIMessage)]


def test_format_metrics_states_figures_and_overdue_total():
    text = format_metrics(metrics())
    assert "Runway: 5.0 months" in text
    assert "Cloud: INR 100,000 (100%) [new category]" in text
    assert "Overdue: 1, total INR 20,000." in text


def test_negative_cash_gives_no_runway_figure():
    m = metrics()
    m.kpis.cash_position, m.kpis.runway_months = -200000, -2.0
    text = format_metrics(m)
    assert "Runway: cannot be computed" in text and "-2.0 months" not in text


def test_parse_handoff():
    valid = {"records", "spend"}
    assert parse_handoff("HANDOFF: records", valid) == "records"
    assert parse_handoff("**Handoff: Spend**", valid) == "spend"
    assert parse_handoff("HANDOFF: nobody", valid) is None
    assert parse_handoff("Your runway is 5 months.", valid) is None


async def test_orchestrator_answers_itself(scripted):
    llms = scripted(fast=[], analyst=["Runway is 5 months."])
    assert await ask(llms, "runway?") == [("kuberai", "Runway is 5 months.")]


async def test_orchestrator_hands_off(scripted):
    llms = scripted(fast=[], analyst=["HANDOFF: dashboard", "I would add a bar chart."])
    assert await ask(llms, "add a chart") == [("dashboard", "I would add a bar chart.")]


async def test_metric_store_failure_still_answers(scripted):
    async def broken():
        raise RuntimeError("db down")

    llms = scripted(fast=[], analyst=["I can't read your data right now."])
    assert await ask(llms, "runway?", broken) == [("kuberai", "I can't read your data right now.")]

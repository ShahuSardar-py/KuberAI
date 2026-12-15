from datetime import date

import pytest
from sqlalchemy.dialects import postgresql

from kuberai.agents.panel import PanelError, make_spec
from kuberai.dashboard.panel_data import build_query, shape
from kuberai.dashboard.spec import PanelSpec, date_bounds, describe, panel_id

PIE = ('{"title": "Revenue by client", "chart": "pie", "group_by": "client", '
       '"filters": {"direction": ["invoices"]}}')


def test_spec_normalizes_and_fits_chart_to_grouping():
    spec = PanelSpec.model_validate_json(PIE)
    assert (spec.group_by, spec.filters.direction) == ("party", ["credit"])
    assert PanelSpec(title="t", chart="pie").chart == "kpi"
    assert PanelSpec(title="t", chart="line", group_by="party").chart == "bar"


def test_panel_id_ignores_title_only():
    a = PanelSpec(title="a", group_by="party")
    assert panel_id(a) == panel_id(PanelSpec(title="b", group_by="party"))
    assert panel_id(a) != panel_id(PanelSpec(title="a", group_by="category"))


def test_date_bounds():
    today = date(2026, 2, 10)
    bounds = lambda r: date_bounds(PanelSpec(title="t", range=r), today)
    assert bounds("last_month") == (date(2026, 1, 1), date(2026, 1, 31))
    assert bounds("this_fy") == (date(2025, 4, 1), today)
    assert bounds("last_12_months") == (date(2025, 3, 1), today)


def test_query_binds_user_text_as_parameters():
    spec = PanelSpec(title="t", group_by="month", filters={"party": "x'; DROP TABLE ledger;--"})
    compiled = build_query(spec, date(2026, 12, 14)).compile(dialect=postgresql.asyncpg.dialect())
    assert "DROP TABLE" not in str(compiled)


def test_pie_folds_the_tail_into_other():
    spec = PanelSpec(title="t", chart="pie", group_by="party")
    data = shape(spec, [(f"c{i}", 10 - i) for i in range(8)])
    assert [p["label"] for p in data["points"]][-1] == "Other (3)"
    assert data["points"][-1]["value"] == 12 and data["total"] == 52


def test_describe_states_what_was_counted():
    text = describe(PanelSpec.model_validate_json(PIE))
    assert text == "Amount · credits (money in) · by party · all time"


async def test_agent_makes_a_spec(scripted):
    spec = await make_spec("pie of clients", llm_factory=scripted(fast=[], analyst=[PIE]))
    assert spec.chart == "pie"


async def test_agent_retries_once_then_gives_up(scripted):
    llms = scripted(fast=[], analyst=['{"chart": "radar"}', PIE])
    assert (await make_spec("x", llm_factory=llms)).title == "Revenue by client"
    with pytest.raises(PanelError):
        await make_spec("x", llm_factory=scripted(fast=[], analyst=["no", "no"]))


async def test_agent_reports_unsupported(scripted):
    llms = scripted(fast=[], analyst=['{"unsupported": "profit is not tracked"}'])
    with pytest.raises(PanelError, match="profit is not tracked"):
        await make_spec("profit by client", llm_factory=llms)


def test_account_grouping_and_direction_words():
    spec = PanelSpec.model_validate({"title": "t", "group_by": "account", "filters": {"direction": ["expense"]}})
    assert spec.filters.direction == ["debit"]
    assert "account" in str(build_query(spec, date(2026, 12, 14)))

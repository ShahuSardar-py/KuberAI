import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from kuberai.agents import build_graph
from kuberai.agents.analyst import FAILED, extract_sql
from kuberai.ledger.guard import UnsafeQuery, validate_sql
from kuberai.ledger.query import QueryResult


@pytest.mark.parametrize("sql", [
    "SELECT SUM(amount) FROM records WHERE party ILIKE '%aws%' AND date >= '2026-10-01';",
    ("WITH m AS (SELECT date_trunc('month', date) AS mon, amount FROM records) "
     "SELECT mon, SUM(amount) FROM m GROUP BY mon ORDER BY mon"),
    "SELECT to_char(date, 'YYYY-MM'), COUNT(*) FROM records GROUP BY 1",
])
def test_guard_allows_reads(sql):
    assert validate_sql(sql)


@pytest.mark.parametrize("sql", [
    "DELETE FROM records",
    "UPDATE records SET amount = 0",
    "DROP TABLE records",
    "SELECT 1; DROP TABLE records",
    "SELECT * FROM accounts",
    "SELECT * FROM pg_catalog.pg_roles",
    "SELECT * FROM records UNION SELECT * FROM clients",
    "SELECT set_config('role', 'kuber', true)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT * INTO copy FROM records",
    "SELECT * FROM records FOR UPDATE",
    "WITH d AS (DELETE FROM records RETURNING *) SELECT * FROM d",
])
def test_guard_rejects_everything_else(sql):
    with pytest.raises(UnsafeQuery):
        validate_sql(sql)


def test_extract_sql():
    assert extract_sql("```sql\nSELECT 1\n```") == "SELECT 1"
    assert extract_sql("Here you go: SELECT 1") == "SELECT 1"
    assert extract_sql("I cannot do that") is None
    assert extract_sql("That was Acme, with one bill. I would select it.") is None


def runner(result, fail_first=False):
    calls = []

    async def run(sql):
        if "DISTINCT category" in sql:
            return QueryResult(["category"], [["Cloud"]])
        calls.append(sql)
        if fail_first and len(calls) == 1:
            raise ValueError("column does not exist")
        return result

    return run


async def ask(scripted, analyst, run):
    graph = build_graph(llm_factory=scripted(fast=[], analyst=analyst), query_runner=run,
                        metrics_provider=_no_metrics)
    out = await graph.ainvoke({"messages": [HumanMessage("what did we pay AWS?")]})
    return [(m.name, m.content) for m in out["messages"] if isinstance(m, AIMessage)]


async def _no_metrics():
    raise RuntimeError("no db")


async def test_analyst_queries_then_answers(scripted):
    run = runner(QueryResult(["total"], [[4200.0]]))
    replies = await ask(scripted, ["HANDOFF: analyst", "SELECT 1", "You paid INR 4,200."], run)
    assert replies == [("analyst", "You paid INR 4,200.\n\nQuery: SELECT 1")]


async def test_analyst_retries_bad_sql_once(scripted):
    run = runner(QueryResult(["total"], [[1.0]]), fail_first=True)
    replies = await ask(scripted, ["HANDOFF: analyst", "SELECT bad", "SELECT 2", "Done."], run)
    assert replies == [("analyst", "Done.\n\nQuery: SELECT 2")]


async def test_analyst_gives_up_after_two_bad_replies(scripted):
    replies = await ask(scripted, ["HANDOFF: analyst", "no idea", "still none"],
                        runner(QueryResult([], [])))
    assert replies == [("analyst", FAILED)]


async def test_analyst_empty_result_skips_the_answer_call(scripted):
    replies = await ask(scripted, ["HANDOFF: analyst", "SELECT 1"],
                        runner(QueryResult(["total"], [[None]])))
    assert replies == [("analyst", "No matching records.\n\nQuery: SELECT 1")]


def follow_up_graph(scripted, analyst, run):
    return build_graph(llm_factory=scripted(fast=[], analyst=analyst), query_runner=run,
                       metrics_provider=_no_metrics, checkpointer=MemorySaver())


async def turns(graph, *questions):
    config = {"configurable": {"thread_id": "t"}}
    for q in questions:
        out = await graph.ainvoke({"messages": [HumanMessage(q)]}, config=config)
    return out["messages"][-1].name, out["messages"][-1].content


FIRST = ["HANDOFF: analyst", "SELECT 1", "You paid INR 4,200."]


async def test_follow_up_is_answered_without_a_new_query(scripted):
    run = runner(QueryResult(["total"], [[4200.0]]))
    graph = follow_up_graph(scripted, [*FIRST, "HANDOFF: analyst", "That total is all AWS."], run)
    assert await turns(graph, "what did we pay AWS?", "who is that to?") == (
        "analyst", "That total is all AWS.")


async def test_follow_up_can_query_again(scripted):
    run = runner(QueryResult(["total"], [[4200.0]]))
    analyst = [*FIRST, "HANDOFF: analyst", "SELECT 2", "October was the same."]
    graph = follow_up_graph(scripted, analyst, run)
    assert await turns(graph, "what did we pay AWS?", "and October?") == (
        "analyst", "October was the same.\n\nQuery: SELECT 2")


async def test_kuberai_still_takes_every_turn(scripted):
    run = runner(QueryResult(["total"], [[4200.0]]))
    graph = follow_up_graph(scripted, [*FIRST, "Hello!"], run)
    assert await turns(graph, "what did we pay AWS?", "hi") == ("kuberai", "Hello!")

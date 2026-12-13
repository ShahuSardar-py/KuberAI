from langchain_core.messages import AIMessage, HumanMessage

from kuberai.agents import build_graph
from kuberai.agents.supervisor import FINISH, parse_route


def test_parse_route():
    valid = {"cashflow", "spend"}
    assert parse_route("spend", valid) == "spend"
    assert parse_route("I'd pick: Cashflow.", valid) == "cashflow"
    assert parse_route("FINISH", valid) == FINISH
    assert parse_route("no idea", valid) == FINISH


async def test_supervisor_routes_then_finishes(scripted):
    llms = scripted(fast=["spend", "FINISH"], analyst=["Cloud spend is up 12%."])
    graph = build_graph(llm_factory=llms)
    out = await graph.ainvoke({"messages": [HumanMessage("Why is spend up?")], "steps": 0})

    replies = [m for m in out["messages"] if isinstance(m, AIMessage)]
    assert [(m.name, m.content) for m in replies] == [("spend", "Cloud spend is up 12%.")]
    assert out["steps"] == 2


async def test_step_guard_stops_loops(scripted, monkeypatch):
    from kuberai.config import get_settings

    monkeypatch.setattr(get_settings(), "max_agent_steps", 2)
    llms = scripted(fast=["cashflow", "spend"] * 5, analyst=["..."] * 10)
    out = await build_graph(llm_factory=llms).ainvoke(
        {"messages": [HumanMessage("loop")], "steps": 0}
    )
    assert out["steps"] == 2


async def test_same_agent_twice_finishes(scripted):
    llms = scripted(fast=["spend", "spend"], analyst=["answer"])
    out = await build_graph(llm_factory=llms).ainvoke(
        {"messages": [HumanMessage("q")], "steps": 0}
    )
    replies = [m for m in out["messages"] if isinstance(m, AIMessage)]
    assert len(replies) == 1 and out["next"] == FINISH

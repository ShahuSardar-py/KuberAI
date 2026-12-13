"""The KuberAI agent graph.

    START -> supervisor -> <specialist> -> supervisor -> ... -> END
"""

from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from kuberai.agents.specialists import SPECIALISTS, Specialist, make_specialist_node
from kuberai.agents.specialists.base import LLMFactory
from kuberai.agents.state import KuberState
from kuberai.agents.supervisor import FINISH, make_supervisor_node
from kuberai.llm.client import get_chat_model


def build_graph(
    llm_factory: LLMFactory = get_chat_model,
    specialists: list[Specialist] | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
):
    specialists = specialists or SPECIALISTS
    g = StateGraph(KuberState)

    g.add_node("supervisor", make_supervisor_node(specialists, llm_factory))
    for spec in specialists:
        g.add_node(spec.name, make_specialist_node(spec, llm_factory))
        g.add_edge(spec.name, "supervisor")

    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor",
        lambda s: s["next"],
        {**{s.name: s.name for s in specialists}, FINISH: END},
    )
    return g.compile(checkpointer=checkpointer)

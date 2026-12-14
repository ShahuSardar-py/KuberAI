r"""The KuberAI agent graph.

    START -> kuberai -> END
                   \-> <specialist> -> END
"""

from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from kuberai.agents.analyst import QueryRunner, make_analyst_node
from kuberai.agents.orchestrator import FINISH, NAME, MetricsProvider, make_orchestrator_node
from kuberai.agents.specialists import SPECIALISTS, Specialist, make_specialist_node
from kuberai.agents.specialists.analyst import ANALYST
from kuberai.agents.specialists.base import LLMFactory
from kuberai.agents.state import KuberState
from kuberai.ledger.query import run_query
from kuberai.llm.client import get_chat_model
from kuberai.metrics.snapshots import get_dashboard_metrics


def build_graph(
    llm_factory: LLMFactory = get_chat_model,
    specialists: list[Specialist] | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    metrics_provider: MetricsProvider = get_dashboard_metrics,
    query_runner: QueryRunner = run_query,
):
    specialists = specialists or SPECIALISTS
    g = StateGraph(KuberState)

    g.add_node(NAME, make_orchestrator_node(specialists, llm_factory, metrics_provider))
    for spec in specialists:
        if spec.name == ANALYST.name:
            node = make_analyst_node(llm_factory, query_runner, metrics_provider)
        else:
            node = make_specialist_node(spec, llm_factory)
        g.add_node(spec.name, node)
        g.add_edge(spec.name, END)

    g.add_edge(START, NAME)
    g.add_conditional_edges(
        NAME,
        lambda s: s["next"],
        {**{s.name: s.name for s in specialists}, FINISH: END},
    )
    return g.compile(checkpointer=checkpointer)

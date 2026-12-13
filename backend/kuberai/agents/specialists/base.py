"""Common shape of a specialist agent.

For now a specialist is a single LLM call with a system prompt. Later stages give
each one tools (ledger queries, invoice parsing, widget creation) and turn it into
a tool-calling ReAct subgraph, without changing how the orchestrator sees it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool

from kuberai.agents.state import KuberState
from kuberai.llm.models import ModelRole

LLMFactory = Callable[[ModelRole], BaseChatModel]


@dataclass(frozen=True)
class Specialist:
    name: str  # graph node name; also what the orchestrator hands off to
    description: str  # shown to the orchestrator to help it hand off
    system_prompt: str
    role: ModelRole = ModelRole.ANALYST
    tools: tuple[BaseTool, ...] = field(default_factory=tuple)


def to_agent_view(messages: list[AnyMessage], self_name: str) -> list[AnyMessage]:
    """Recast other agents' replies as user-side context so every provider gets a
    well-formed conversation (no assistant turns it didn't write, no trailing assistant)."""
    out: list[AnyMessage] = []
    for m in messages:
        if isinstance(m, AIMessage) and m.name and m.name != self_name:
            out.append(HumanMessage(content=f"[{m.name} agent]: {m.content}"))
        else:
            out.append(m)
    return out


def make_specialist_node(spec: Specialist, llm_factory: LLMFactory):
    async def node(state: KuberState) -> dict:
        llm = llm_factory(spec.role)
        system = f"{spec.system_prompt}\n\n{state.get('context', '')}".strip()
        msgs = [SystemMessage(content=system), *to_agent_view(state["messages"], spec.name)]
        reply = await llm.ainvoke(msgs)
        return {"messages": [AIMessage(content=reply.content, name=spec.name)]}

    node.__name__ = f"{spec.name}_node"
    return node

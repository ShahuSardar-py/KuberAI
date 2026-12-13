"""Supervisor: picks the next specialist, or ends the turn."""

from __future__ import annotations

import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from kuberai.agents.specialists.base import LLMFactory, Specialist, to_agent_view
from kuberai.agents.state import KuberState
from kuberai.config import get_settings
from kuberai.llm.models import ModelRole

FINISH = "FINISH"


def _system_prompt(specialists: list[Specialist]) -> str:
    roster = "\n".join(f"- {s.name}: {s.description}" for s in specialists)
    return (
        "You are the supervisor of KuberAI, a finance assistant for small firms. "
        "Route the user's request to the best specialist. Specialists:\n"
        f"{roster}\n\n"
        f"When the request has been fully answered, reply {FINISH}. "
        "Don't send work to a specialist that has already answered the same question."
    )


def parse_route(text: str, valid: set[str]) -> str:
    """Pull the first valid agent name (or FINISH) out of the model's reply."""
    for token in re.findall(r"[A-Za-z_]+", text):
        if token.upper() == FINISH:
            return FINISH
        if token.lower() in valid:
            return token.lower()
    return FINISH  # unparseable: end the turn rather than loop


def make_supervisor_node(specialists: list[Specialist], llm_factory: LLMFactory):
    names = {s.name for s in specialists}
    system = _system_prompt(specialists)
    question = (
        f"Who should act next? Reply with exactly one word from: "
        f"{', '.join(sorted(names))}, {FINISH}."
    )

    async def supervisor(state: KuberState) -> dict:
        steps = state.get("steps", 0)
        if steps >= get_settings().max_agent_steps:
            return {"next": FINISH}
        llm = llm_factory(ModelRole.FAST)
        msgs = [
            SystemMessage(content=system),
            *to_agent_view(state["messages"], "supervisor"),
            HumanMessage(content=question),
        ]
        reply = await llm.ainvoke(msgs)
        route = parse_route(str(reply.content), names)
        # Small models tend to re-pick the agent that just answered instead of
        # finishing. Sending it straight back never helps, so end the turn.
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.name == route:
            route = FINISH
        return {"next": route, "steps": steps + 1}

    return supervisor

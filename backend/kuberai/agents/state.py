"""Shared graph state."""

from __future__ import annotations

import operator
from typing import Annotated, Any

from langgraph.graph import MessagesState


class KuberState(MessagesState):
    # Set by the orchestrator: name of the specialist to hand off to, or "FINISH".
    next: str
    # The metric-store snapshot the orchestrator read, passed on in a handoff.
    context: str
    # The analyst's last query and its rows, for answering follow-ups.
    last_result: str
    # Dashboard changes proposed by agents (add/update widget). Applied by the
    # dashboard service in a later stage. Appended, never overwritten.
    dashboard_ops: Annotated[list[dict[str, Any]], operator.add]

"""Shared graph state."""

from __future__ import annotations

import operator
from typing import Annotated, Any

from langgraph.graph import MessagesState


class KuberState(MessagesState):
    # Set by the supervisor: name of the next agent, or "FINISH".
    next: str
    # Number of supervisor hops this turn. A guard against routing loops.
    steps: int
    # Dashboard changes proposed by agents (add/update widget). Applied by the
    # dashboard service in a later stage. Appended, never overwritten.
    dashboard_ops: Annotated[list[dict[str, Any]], operator.add]

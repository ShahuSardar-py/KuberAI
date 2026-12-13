"""Shared app-level singletons."""

from __future__ import annotations

from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver

from kuberai.agents import build_graph


@lru_cache
def get_graph():
    # In-memory checkpointer keeps per-thread conversation history.
    # Swap for a Postgres/SQLite saver once persistence lands.
    return build_graph(checkpointer=MemorySaver())

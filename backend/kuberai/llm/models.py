"""Model roles: agents ask for a *role*, config decides which concrete model backs it.

That lets us swap providers or route cheap work to cheap models without touching agents.
"""

from __future__ import annotations

from enum import StrEnum

from kuberai.config import Settings, get_settings


class ModelRole(StrEnum):
    ANALYST = "analyst"  # reasoning over finance data; specialist agents
    FAST = "fast"  # routing, classification, short extraction


def resolve_model(role: ModelRole, settings: Settings | None = None) -> str:
    """Return the LiteLLM model string to use for a role."""
    s = settings or get_settings()
    name = {ModelRole.ANALYST: s.model_analyst, ModelRole.FAST: s.model_fast}[role]
    if s.use_proxy and not name.startswith("litellm_proxy/"):
        # LiteLLM's provider prefix for an OpenAI-compatible LiteLLM proxy.
        name = f"litellm_proxy/{name}"
    return name

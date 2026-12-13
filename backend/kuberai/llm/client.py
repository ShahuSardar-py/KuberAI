"""LiteLLM wiring.

Two entry points:
- `get_chat_model(role)`: a LangChain chat model (backed by LiteLLM) for LangGraph nodes.
- `acomplete(messages, role)`: a raw async LiteLLM call, for non-graph uses.

Both work in direct mode (LiteLLM SDK -> provider) and proxy mode (-> LiteLLM proxy).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import litellm
from langchain_core.language_models import BaseChatModel
from langchain_litellm import ChatLiteLLM

from kuberai.config import Settings, get_settings
from kuberai.llm.models import ModelRole, resolve_model

litellm.drop_params = True  # drop params a given provider doesn't support, don't error


def _connection_kwargs(s: Settings) -> dict[str, Any]:
    if not s.use_proxy:
        return {}
    return {"api_base": s.litellm_proxy_url, "api_key": s.litellm_proxy_key}


def build_chat_model(model: str, settings: Settings | None = None, **overrides: Any) -> BaseChatModel:
    """Build a LangChain chat model for an explicit LiteLLM model string."""
    s = settings or get_settings()
    conn = _connection_kwargs(s)
    params: dict[str, Any] = {
        "model": model,
        "temperature": s.llm_temperature,
        "max_tokens": s.llm_max_tokens,
        "request_timeout": s.llm_timeout,
        "max_retries": s.llm_num_retries,
    }
    params.update(conn)
    params.update(overrides)
    return ChatLiteLLM(**params)


@lru_cache
def get_chat_model(role: ModelRole = ModelRole.ANALYST) -> BaseChatModel:
    """Cached chat model for a role. This is what agents use."""
    return build_chat_model(resolve_model(role))


async def acomplete(
    messages: list[dict[str, Any]],
    role: ModelRole = ModelRole.FAST,
    **kwargs: Any,
) -> str:
    """Raw async LiteLLM completion; returns the text of the first choice."""
    s = get_settings()
    resp = await litellm.acompletion(
        model=resolve_model(role, s),
        messages=messages,
        temperature=s.llm_temperature,
        max_tokens=s.llm_max_tokens,
        timeout=s.llm_timeout,
        num_retries=s.llm_num_retries,
        **_connection_kwargs(s),
        **kwargs,
    )
    return resp.choices[0].message.content or ""

"""LLM access layer. Every model call in KuberAI goes through here (LiteLLM)."""

from kuberai.llm.client import acomplete, build_chat_model, get_chat_model
from kuberai.llm.models import ModelRole, resolve_model

__all__ = ["ModelRole", "acomplete", "build_chat_model", "get_chat_model", "resolve_model"]

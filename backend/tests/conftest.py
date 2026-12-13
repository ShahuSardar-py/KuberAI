import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from kuberai.llm.models import ModelRole


class ScriptedLLMs:
    """Fake LLM factory: a separate scripted reply queue per model role."""

    def __init__(self, fast: list[str], analyst: list[str]):
        self._models = {
            ModelRole.FAST: GenericFakeChatModel(messages=iter(AIMessage(t) for t in fast)),
            ModelRole.ANALYST: GenericFakeChatModel(messages=iter(AIMessage(t) for t in analyst)),
        }

    def __call__(self, role: ModelRole):
        return self._models[role]


@pytest.fixture
def scripted():
    return ScriptedLLMs

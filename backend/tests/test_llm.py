from kuberai.config import Settings
from kuberai.llm import build_chat_model
from kuberai.llm.models import ModelRole, resolve_model


def test_direct_mode_uses_raw_model_names():
    s = Settings(litellm_proxy_url=None, model_fast="openai/gpt-x", model_analyst="anthropic/y")
    assert resolve_model(ModelRole.FAST, s) == "openai/gpt-x"
    assert resolve_model(ModelRole.ANALYST, s) == "anthropic/y"


def test_proxy_mode_prefixes_aliases():
    s = Settings(litellm_proxy_url="http://localhost:4000", model_fast="kuber-fast")
    assert resolve_model(ModelRole.FAST, s) == "litellm_proxy/kuber-fast"


def test_build_chat_model_passes_proxy_settings():
    s = Settings(litellm_proxy_url="http://localhost:4000", litellm_proxy_key="sk-test")
    m = build_chat_model("litellm_proxy/kuber-fast", settings=s)
    assert m.model == "litellm_proxy/kuber-fast"
    assert m.api_base == "http://localhost:4000"

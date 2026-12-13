"""Application settings, loaded from environment / `.env`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo-root .env. Loaded into os.environ so LiteLLM can see provider keys
# (ANTHROPIC_API_KEY, OPENAI_API_KEY, ...), which it reads straight from the environment.
ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KUBER_", extra="ignore")

    env: str = "dev"

    # LiteLLM: empty proxy URL = direct SDK mode
    litellm_proxy_url: str | None = None
    litellm_proxy_key: str | None = None

    # Model per role (LiteLLM model strings, or proxy aliases in proxy mode)
    model_analyst: str = "anthropic/claude-sonnet-5-5"
    model_fast: str = "anthropic/claude-haiku-5-5"

    llm_temperature: float = 0.0
    llm_max_tokens: int = 2048
    llm_timeout: float = 60.0
    llm_num_retries: int = 2

    # App database (Postgres). Unused until the persistence stage.
    database_url: str | None = None

    # Agent graph
    max_agent_steps: int = 6

    @property
    def use_proxy(self) -> bool:
        return bool(self.litellm_proxy_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()

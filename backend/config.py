"""Env-driven application settings.

All configuration enters the process here. Nothing else reads os.environ
directly. Required secrets have no default so a misconfigured deploy fails at
import time rather than mid-request. See env.example for the full variable list.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # OpenAI-compatible LLM endpoint. base_url and api_key are required: the
    # agent cannot run without them, so we refuse to boot in a half-configured
    # state. Naming follows the existing .env (MODEL_API_*), not the LLM_*
    # names in the older doc draft; the deviation is logged in PROGRESS.md.
    model_api_base_url: str = Field(..., description="OpenAI-compatible base URL")
    model_api_key: str = Field(..., description="API key for the LLM endpoint")
    # Default is a model verified to be served by the configured endpoint and to
    # support OpenAI tool-calling (needed by the ReAct agent). Override per env.
    llm_model: str = Field(
        default="gpt-oss-120b",
        description="Chat model name the endpoint expects",
    )

    # RAG. Embeddings come from the same OpenAI-compatible gateway (an /embeddings
    # call), so no local sentence-transformers / torch stack is required.
    embedding_model: str = Field(
        default="nomic-embed-text-v1.5",
        description="Embedding model name the endpoint expects",
    )
    # Directory for the persisted vector index. Env var kept as CHROMA_PATH for
    # continuity; the store itself is a lightweight numpy index, not Chroma
    # (substitution logged in PROGRESS.md).
    chroma_path: str = Field(default="./data/index")

    # API. Comma-separated list of allowed browser origins (the frontend calls
    # the API directly, so CORS must name every deployed frontend URL). An
    # optional regex covers ephemeral origins such as Vercel preview deploys,
    # e.g. API_CORS_ORIGIN_REGEX=https://.*\.vercel\.app
    api_cors_origin: str = Field(default="http://localhost:3000")
    api_cors_origin_regex: str | None = Field(default=None)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origin.split(",") if o.strip()]

    # Agent loop. Hard iteration cap from AGENT.md A.4.
    agent_max_iterations: int = Field(default=8, ge=1)
    request_timeout_seconds: float = Field(default=90.0, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings singleton.

    Cached so the .env is parsed once. Tests can clear the cache to inject a
    different environment.
    """
    return Settings()

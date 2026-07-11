"""Provider-agnostic chat model factory.

One place builds the LLM. Everything speaks the OpenAI-compatible protocol via
langchain-openai's ChatOpenAI, so pointing at a hosted API or a self-hosted /
HPC-served model is a config change, not a code change.
"""

from __future__ import annotations

from langchain_openai import ChatOpenAI

from backend.config import get_settings


def get_chat_model(temperature: float = 0.0) -> ChatOpenAI:
    """Return a chat model configured from environment settings.

    temperature defaults to 0 for reproducible triage reasoning.
    """
    s = get_settings()
    return ChatOpenAI(
        base_url=s.model_api_base_url,
        api_key=s.model_api_key,
        model=s.llm_model,
        temperature=temperature,
        timeout=s.request_timeout_seconds,
    )

"""LLM provider factory — selects implementation by environment variable.

LLM_PROVIDER=openai  -> OpenAIProvider (reads OPENAI_API_KEY from env)
LLM_PROVIDER=fake    -> FakeLLMProvider (for tests, never calls a real API)
"""

from __future__ import annotations

import os

from app.core.config import settings
from app.llm.fake import FakeLLMProvider
from app.llm.openai import OpenAIProvider
from app.llm.provider import LLMProvider


def get_llm_provider(
    provider_name: str | None = None,
    model: str | None = None,
) -> LLMProvider:
    """Build an LLM provider from configuration.

    provider_name overrides the LLM_PROVIDER environment variable.
    """
    name = (provider_name or os.environ.get("LLM_PROVIDER", settings.llm_provider)).lower()

    if name == "openai":
        return OpenAIProvider(
            model=model or settings.llm_model,
            max_retries=settings.llm_max_retries,
            timeout_seconds=settings.llm_timeout_seconds,
            cost_limit_usd=settings.llm_cost_limit_usd,
        )
    if name == "fake":
        return FakeLLMProvider(model=model or settings.llm_model)
    raise ValueError(
        f"Unknown LLM provider '{name}'. Use 'openai' or 'fake'."
    )

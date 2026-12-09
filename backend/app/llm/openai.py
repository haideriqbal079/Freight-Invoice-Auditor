"""OpenAI LLM provider implementation."""

from __future__ import annotations

import os
from typing import Any

from openai import AsyncOpenAI

from app.llm.provider import LLMProvider, LLMResponse, LLMCost

# OpenAI pricing (USD per 1k tokens) as of model list.  Update when models
# change or prices are adjusted.
_PRICING = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
}


class OpenAIProvider(LLMProvider):
    """OpenAI chat-completions provider."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        *,
        max_retries: int = 2,
        timeout_seconds: float = 60.0,
        cost_limit_usd: float = 1.0,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        super().__init__(
            model=model,
            max_retries=max_retries,
            timeout_seconds=timeout_seconds,
            cost_limit_usd=cost_limit_usd,
        )
        self._client = AsyncOpenAI(
            api_key=api_key or os.environ.get("OPENAI_API_KEY"),
            base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
            timeout=timeout_seconds,
            max_retries=0,  # we handle retries ourselves
        )

    @classmethod
    def from_env(cls, model: str | None = None) -> "OpenAIProvider":
        """Build from environment variables."""
        return cls(
            model=model or os.environ.get("LLM_MODEL", "gpt-4o-mini"),
            cost_limit_usd=float(
                os.environ.get("LLM_COST_LIMIT_USD", "1.0")
            ),
            timeout_seconds=float(
                os.environ.get("LLM_TIMEOUT_SECONDS", "60.0")
            ),
            max_retries=int(os.environ.get("LLM_MAX_RETRIES", "2")),
        )

    def _pricing(self) -> tuple[float, float]:
        entry = _PRICING.get(self.model, {"input": 0.0, "output": 0.0})
        return entry["input"], entry["output"]

    async def _complete_once(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        response_format: dict[str, Any] | None,
        seed: int | None,
    ) -> LLMResponse:
        import time

        start = time.perf_counter()

        create_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        if response_format is not None:
            create_kwargs["response_format"] = response_format
        if seed is not None:
            create_kwargs["seed"] = seed

        response = await self._client.chat.completions.create(**create_kwargs)

        latency = time.perf_counter() - start

        usage = response.usage
        input_tokens = usage.prompt_tokens if usage else 0
        output_tokens = usage.completion_tokens if usage else 0
        in_price, out_price = self._pricing()
        cost = self._build_cost(input_tokens, output_tokens, in_price, out_price)

        llm_response = LLMResponse(
            content=response.choices[0].message.content or "",
            provider="openai",
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_seconds=latency,
            cost=cost,
            raw={
                "id": response.id,
                "created": response.created,
                "system_fingerprint": response.system_fingerprint,
            },
        )
        self._record(llm_response)
        return llm_response

"""Fake LLM provider for tests — returns canned responses, never calls a real API."""

from __future__ import annotations

from typing import Any

from app.llm.provider import LLMProvider, LLMResponse, LLMCost


class FakeLLMProvider(LLMProvider):
    """Deterministic fake provider for unit tests.

    Configure a mapping of response content keyed by a substring of the
    user's last message.  If no key matches, returns a default canned JSON.
    """

    def __init__(
        self,
        responses: dict[str, str] | None = None,
        default_response: str = '{"ok": true}',
        model: str = "fake-model",
        input_price_per_1k: float = 0.0,
        output_price_per_1k: float = 0.0,
        cost_limit_usd: float = 1.0,
    ):
        super().__init__(model=model, cost_limit_usd=cost_limit_usd)
        self.responses = responses or {}
        self.default_response = default_response
        self.input_price_per_1k = input_price_per_1k
        self.output_price_per_1k = output_price_per_1k
        self.calls: list[dict[str, Any]] = []

    def _complete_once(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        response_format: dict[str, Any] | None,
        seed: int | None,
    ) -> LLMResponse:
        user_text = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_text = m.get("content", "")
                break

        content = self.default_response
        for key, value in self.responses.items():
            if key in user_text:
                content = value
                break

        self.calls.append(
            {
                "messages": messages,
                "temperature": temperature,
                "response_format": response_format,
                "seed": seed,
            }
        )

        input_tokens = len(user_text.split()) + 5
        output_tokens = len(content.split()) + 5
        cost = self._build_cost(
            input_tokens, output_tokens, self.input_price_per_1k, self.output_price_per_1k
        )

        response = LLMResponse(
            content=content,
            provider="fake",
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_seconds=0.0,
            cost=cost,
            raw={},
        )
        self._record(response)
        return response

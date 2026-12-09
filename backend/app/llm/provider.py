"""Abstract LLM provider interface.

Implementations must be pure functions of their inputs — no side effects
beyond the LLM call itself.  All secrets are read from environment variables
by the factory, never hard-coded here.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMCost:
    """Estimated cost for a single LLM call (USD)."""

    input_tokens: int
    output_tokens: int
    input_cost_usd: float
    output_cost_usd: float
    total_cost_usd: float = field(init=False)

    def __post_init__(self) -> None:
        self.total_cost_usd = self.input_cost_usd + self.output_cost_usd


@dataclass
class LLMResponse:
    """Structured response from an LLM provider."""

    content: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_seconds: float
    cost: LLMCost
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def total_cost_usd(self) -> float:
        return self.cost.total_cost_usd


class LLMProviderError(Exception):
    """Raised when an LLM provider call fails after retries."""


class LLMProvider(ABC):
    """Abstract LLM provider.

    Subclasses implement a single chat/completion call.  Retry, timeout,
    cost tracking and cost-limit enforcement live in the base class so each
    implementation stays small and testable.
    """

    def __init__(
        self,
        model: str,
        *,
        max_retries: int = 2,
        timeout_seconds: float = 60.0,
        cost_limit_usd: float = 1.0,
    ):
        self.model = model
        self.max_retries = max_retries
        self.timeout_seconds = timeout_seconds
        self.cost_limit_usd = cost_limit_usd
        self._calls: list[LLMResponse] = []

    @property
    def name(self) -> str:
        return self.__class__.__name__

    def total_cost_usd(self) -> float:
        return sum(c.total_cost_usd for c in self._calls)

    def call_count(self) -> int:
        return len(self._calls)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        response_format: dict[str, Any] | None = None,
        seed: int | None = None,
    ) -> LLMResponse:
        """Complete a chat request with retries, timeout and cost tracking.

        Raises LLMProviderError if all retries fail or the cost limit would
        be exceeded.
        """
        # Cost-limit pre-check
        if self.total_cost_usd() >= self.cost_limit_usd:
            raise LLMProviderError(
                f"Per-document cost limit {self.cost_limit_usd:.2f} USD reached"
            )

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return self._complete_once(
                    messages,
                    temperature=temperature,
                    response_format=response_format,
                    seed=seed,
                )
            except LLMProviderError:
                raise  # don't retry hard failures (e.g. cost limit)
            except Exception as exc:  # noqa: BLE001 — retry on transient errors
                last_error = exc
                if attempt < self.max_retries:
                    backoff = 0.5 * (2 ** attempt)
                    time.sleep(backoff)
                    continue

        raise LLMProviderError(
            f"LLM call failed after {self.max_retries + 1} attempts: {last_error}"
        )

    # ------------------------------------------------------------------
    # Abstract implementation hook
    # ------------------------------------------------------------------

    @abstractmethod
    def _complete_once(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        response_format: dict[str, Any] | None,
        seed: int | None,
    ) -> LLMResponse:
        """Single LLM call, implemented by subclass."""

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _record(self, response: LLMResponse) -> None:
        self._calls.append(response)

    def _build_cost(
        self,
        input_tokens: int,
        output_tokens: int,
        input_price_per_1k: float,
        output_price_per_1k: float,
    ) -> LLMCost:
        return LLMCost(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            input_cost_usd=(input_tokens / 1000.0) * input_price_per_1k,
            output_cost_usd=(output_tokens / 1000.0) * output_price_per_1k,
        )

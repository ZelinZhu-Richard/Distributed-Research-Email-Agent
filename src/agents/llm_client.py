"""Async Anthropic SDK wrapper with strict structured outputs and retry logic.

Uses the tool_use mechanism with forced tool choice to guarantee the model
returns JSON conforming to a caller-supplied schema.  Implements exponential
backoff with jitter on 429 (rate-limit) and 529 (overloaded) responses.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
from typing import Any

import anthropic

from src.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Production-grade async Anthropic API client.

    Features:
      - Forced tool-use for deterministic structured output.
      - Exponential backoff with full jitter on transient API errors.
      - Configurable model, max-tokens, and concurrency.
    """

    def __init__(self) -> None:
        if not settings.anthropic_api_key:
            raise ValueError(
                "RA_ANTHROPIC_API_KEY is not set. "
                "Export it or add it to your .env file."
            )
        self._client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._semaphore = asyncio.Semaphore(settings.agent_max_concurrency)

    # ── Public API ────────────────────────────────────────────────────────

    async def structured_call(
        self,
        *,
        system_prompt: str,
        user_message: str,
        tool_name: str,
        tool_description: str,
        input_schema: dict[str, Any],
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        """Call the model and return validated structured output.

        Forces the model to invoke the specified tool, then extracts and
        returns the ``input`` dict from the tool-use content block.

        Raises ``LLMError`` if all retries are exhausted.
        """
        model = model or settings.anthropic_model
        max_tokens = max_tokens or settings.anthropic_max_tokens

        tool_def: dict[str, Any] = {
            "name": tool_name,
            "description": tool_description,
            "input_schema": input_schema,
        }

        async with self._semaphore:
            return await self._call_with_backoff(
                system_prompt=system_prompt,
                user_message=user_message,
                tool_def=tool_def,
                tool_name=tool_name,
                model=model,
                max_tokens=max_tokens,
            )

    # ── Internals ─────────────────────────────────────────────────────────

    async def _call_with_backoff(
        self,
        *,
        system_prompt: str,
        user_message: str,
        tool_def: dict[str, Any],
        tool_name: str,
        model: str,
        max_tokens: int,
    ) -> dict[str, Any]:
        """Execute the API call with exponential backoff on transient errors."""
        last_error: Exception | None = None

        for attempt in range(1, settings.retry_max_attempts + 1):
            try:
                logger.info(
                    "LLM call",
                    extra={
                        "tool": tool_name,
                        "model": model,
                        "attempt": attempt,
                    },
                )

                response = await self._client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    system=system_prompt,
                    tools=[tool_def],
                    tool_choice={"type": "tool", "name": tool_name},
                    messages=[{"role": "user", "content": user_message}],
                )

                # Extract the tool-use block.
                for block in response.content:
                    if block.type == "tool_use" and block.name == tool_name:
                        logger.info(
                            "LLM call succeeded",
                            extra={
                                "tool": tool_name,
                                "input_tokens": response.usage.input_tokens,
                                "output_tokens": response.usage.output_tokens,
                            },
                        )
                        return block.input  # type: ignore[return-value]

                raise LLMError(
                    f"Model did not return a tool_use block for '{tool_name}'. "
                    f"Stop reason: {response.stop_reason}"
                )

            except anthropic.RateLimitError as exc:
                last_error = exc
                delay = self._backoff_delay(attempt)
                logger.warning(
                    "LLM rate-limited (429)",
                    extra={"attempt": attempt, "retry_in_s": f"{delay:.2f}"},
                )
                await asyncio.sleep(delay)

            except anthropic.APIStatusError as exc:
                if exc.status_code == 529:
                    last_error = exc
                    delay = self._backoff_delay(attempt)
                    logger.warning(
                        "LLM overloaded (529)",
                        extra={"attempt": attempt, "retry_in_s": f"{delay:.2f}"},
                    )
                    await asyncio.sleep(delay)
                else:
                    raise LLMError(
                        f"Anthropic API error {exc.status_code}: {exc.message}"
                    ) from exc

            except anthropic.APIConnectionError as exc:
                last_error = exc
                delay = self._backoff_delay(attempt)
                logger.warning(
                    "LLM connection error",
                    extra={"attempt": attempt, "error": str(exc), "retry_in_s": f"{delay:.2f}"},
                )
                await asyncio.sleep(delay)

        raise LLMError(
            f"All {settings.retry_max_attempts} LLM retries exhausted. "
            f"Last error: {last_error}"
        )

    @staticmethod
    def _backoff_delay(attempt: int) -> float:
        """Exponential backoff with full jitter (matches scraper pattern)."""
        exp = settings.retry_base_delay_s * (2 ** (attempt - 1))
        cap = min(exp, settings.retry_max_delay_s)
        return random.uniform(0, cap)

    async def close(self) -> None:
        """Close the underlying HTTP transport."""
        await self._client.close()


class LLMError(Exception):
    """Raised when an LLM call fails after all retries."""

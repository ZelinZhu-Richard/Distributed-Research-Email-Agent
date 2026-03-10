"""Async HTTP client with per-domain rate limiting and retry logic.

Wraps ``aiohttp.ClientSession`` and integrates the ``TokenBucketRateLimiter``
so callers never have to think about throttling or transient-failure recovery.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import aiohttp

from src.config import settings
from src.logging_config import new_trace_id
from src.scraper.rate_limiter import TokenBucketRateLimiter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScrapeResult:
    """Immutable container for a completed scrape attempt."""

    url: str
    status_code: int
    html: str | None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status_code == 200 and self.html is not None


class ScraperClient:
    """Production-grade async HTTP client.

    Features:
      - Per-domain token-bucket rate limiting.
      - Exponential backoff with jitter on 429 / 5xx responses.
      - Configurable concurrency via ``asyncio.Semaphore``.
      - Polite User-Agent identification.
    """

    def __init__(
        self,
        rate_limiter: TokenBucketRateLimiter | None = None,
    ) -> None:
        self._limiter = rate_limiter or TokenBucketRateLimiter()
        self._semaphore = asyncio.Semaphore(settings.scraper_max_concurrency)
        self._session: aiohttp.ClientSession | None = None

    # ── Lifecycle ─────────────────────────────────────────────────────────

    async def open(self) -> None:
        """Create the underlying ``aiohttp`` session."""
        if self._session is not None:
            return
        timeout = aiohttp.ClientTimeout(total=settings.scraper_request_timeout_s)
        self._session = aiohttp.ClientSession(
            timeout=timeout,
            headers={"User-Agent": settings.scraper_user_agent},
        )
        logger.info("ScraperClient session opened.")

    async def close(self) -> None:
        """Gracefully close the HTTP session."""
        if self._session is not None:
            await self._session.close()
            self._session = None
            logger.info("ScraperClient session closed.")

    async def __aenter__(self) -> "ScraperClient":
        await self.open()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    # ── Public API ────────────────────────────────────────────────────────

    async def fetch(self, url: str) -> ScrapeResult:
        """Fetch a single URL, respecting rate limits and retries.

        Returns a ``ScrapeResult`` regardless of success or failure so the
        caller never needs to handle raw exceptions for HTTP-level errors.
        """
        trace_id = new_trace_id()
        domain = urlparse(url).netloc

        async with self._semaphore:
            return await self._fetch_with_retry(url, domain, trace_id)

    async def fetch_many(self, urls: list[str]) -> list[ScrapeResult]:
        """Fetch multiple URLs concurrently.

        The concurrency semaphore and per-domain rate limiters ensure
        we never overwhelm any single target.
        """
        tasks = [asyncio.create_task(self.fetch(url)) for url in urls]
        return list(await asyncio.gather(*tasks))

    # ── Internals ─────────────────────────────────────────────────────────

    async def _fetch_with_retry(
        self, url: str, domain: str, trace_id: str
    ) -> ScrapeResult:
        """Execute a GET request with exponential backoff on transient errors."""
        assert self._session is not None, "Call `open()` before fetching."

        last_error: str | None = None

        for attempt in range(1, settings.retry_max_attempts + 1):
            async with self._limiter.acquire(domain):
                try:
                    logger.info(
                        "Fetching URL",
                        extra={
                            "url": url,
                            "attempt": attempt,
                            "trace_id": trace_id,
                        },
                    )
                    async with self._session.get(url) as resp:
                        status = resp.status

                        if status == 200:
                            html = await resp.text()
                            logger.info(
                                "Fetch succeeded",
                                extra={
                                    "url": url,
                                    "status": status,
                                    "bytes": len(html),
                                },
                            )
                            return ScrapeResult(
                                url=url, status_code=status, html=html
                            )

                        # ── Retryable status codes ────────────────────────
                        if status == 429 or 500 <= status < 600:
                            last_error = f"HTTP {status}"
                            delay = self._backoff_delay(attempt)

                            # Honour Retry-After header when present.
                            retry_after = resp.headers.get("Retry-After")
                            if retry_after and retry_after.isdigit():
                                delay = max(delay, float(retry_after))

                            logger.warning(
                                "Retryable HTTP error",
                                extra={
                                    "url": url,
                                    "status": status,
                                    "attempt": attempt,
                                    "retry_in_s": f"{delay:.2f}",
                                },
                            )
                            await asyncio.sleep(delay)
                            continue

                        # ── Non-retryable status codes ────────────────────
                        body_preview = (await resp.text())[:500]
                        logger.error(
                            "Non-retryable HTTP error",
                            extra={"url": url, "status": status, "body": body_preview},
                        )
                        return ScrapeResult(
                            url=url,
                            status_code=status,
                            html=None,
                            error=f"HTTP {status}",
                        )

                except asyncio.TimeoutError:
                    last_error = "Timeout"
                    logger.warning(
                        "Request timed out",
                        extra={"url": url, "attempt": attempt},
                    )
                except aiohttp.ClientError as exc:
                    last_error = str(exc)
                    logger.warning(
                        "Client error",
                        extra={"url": url, "attempt": attempt, "error": last_error},
                    )

            # Backoff before next attempt (outside the rate-limiter context).
            if attempt < settings.retry_max_attempts:
                delay = self._backoff_delay(attempt)
                await asyncio.sleep(delay)

        # All retries exhausted.
        logger.error(
            "All retries exhausted",
            extra={"url": url, "last_error": last_error},
        )
        return ScrapeResult(url=url, status_code=0, html=None, error=last_error)

    @staticmethod
    def _backoff_delay(attempt: int) -> float:
        """Exponential backoff with full jitter.

        delay = random(0, min(cap, base * 2^attempt))
        """
        exp = settings.retry_base_delay_s * (2 ** (attempt - 1))
        cap = min(exp, settings.retry_max_delay_s)
        return random.uniform(0, cap)

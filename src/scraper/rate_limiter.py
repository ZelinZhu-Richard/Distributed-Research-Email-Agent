"""Per-domain Token Bucket rate limiter (fully async).

The token bucket algorithm allows controlled bursting while maintaining a
long-term average rate.  Each domain gets its own bucket so one slow
university site cannot starve another.

Usage as a decorator::

    limiter = TokenBucketRateLimiter()

    @limiter.limit("example.com")
    async def fetch_page(url: str) -> str: ...

Usage as a context-manager::

    async with limiter.acquire("example.com"):
        await session.get(url)
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import AsyncIterator, Callable, Awaitable, Any, TypeVar, ParamSpec

from src.config import settings

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


@dataclass
class _Bucket:
    """Internal state for a single token bucket."""

    tokens: float
    capacity: int
    refill_rate: float  # tokens per second
    last_refill: float = field(default_factory=time.monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def _refill(self) -> None:
        """Add tokens based on elapsed time since last refill."""
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now


class TokenBucketRateLimiter:
    """Async-safe, per-domain token bucket rate limiter.

    Parameters are read from ``Settings`` at construction time but can be
    overridden per-instance.
    """

    def __init__(
        self,
        tokens_per_second: float | None = None,
        bucket_capacity: int | None = None,
    ) -> None:
        self._rate = tokens_per_second or settings.rate_limit_tokens_per_second
        self._capacity = bucket_capacity or settings.rate_limit_bucket_capacity
        self._buckets: dict[str, _Bucket] = {}
        self._global_lock = asyncio.Lock()

    async def _get_bucket(self, domain: str) -> _Bucket:
        """Return (or lazily create) the bucket for *domain*."""
        if domain not in self._buckets:
            async with self._global_lock:
                # Double-check after acquiring the lock.
                if domain not in self._buckets:
                    self._buckets[domain] = _Bucket(
                        tokens=float(self._capacity),
                        capacity=self._capacity,
                        refill_rate=self._rate,
                    )
                    logger.debug(
                        "Created rate-limit bucket",
                        extra={"domain": domain, "rate": self._rate, "capacity": self._capacity},
                    )
        return self._buckets[domain]

    @asynccontextmanager
    async def acquire(self, domain: str) -> AsyncIterator[None]:
        """Async context manager that blocks until a token is available.

        Yields control only after consuming exactly one token from the
        bucket for *domain*.
        """
        bucket = await self._get_bucket(domain)

        while True:
            async with bucket.lock:
                bucket._refill()
                if bucket.tokens >= 1.0:
                    bucket.tokens -= 1.0
                    logger.debug(
                        "Token consumed",
                        extra={"domain": domain, "remaining": f"{bucket.tokens:.2f}"},
                    )
                    break
                # Calculate how long to wait for one token.
                deficit = 1.0 - bucket.tokens
                wait_time = deficit / bucket.refill_rate

            logger.debug(
                "Rate-limited; waiting",
                extra={"domain": domain, "wait_s": f"{wait_time:.3f}"},
            )
            await asyncio.sleep(wait_time)

        yield  # caller performs the request here

    def limit(self, domain: str) -> Callable[
        [Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]
    ]:
        """Decorator form of the rate limiter for a fixed domain."""

        def decorator(fn: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
            async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                async with self.acquire(domain):
                    return await fn(*args, **kwargs)

            return wrapper

        return decorator

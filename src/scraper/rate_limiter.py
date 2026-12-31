"""Per-site pacing, so one directory scan never hammers a small department server."""

from __future__ import annotations

import asyncio
import time


class RateLimiter:
    def __init__(self, per_second: float) -> None:
        self._gap = 1.0 / per_second
        self._next: dict[str, float] = {}

    async def wait(self, site: str, at_least: float = 0.0) -> None:
        """Reserve the site's next free slot, then sleep until it."""
        now = time.monotonic()
        slot = max(now + at_least, self._next.get(site, now))
        self._next[site] = slot + self._gap
        await asyncio.sleep(slot - now)

"""A polite web client: obeys robots.txt, paces itself, retries what is worth retrying."""

from __future__ import annotations

import asyncio
import logging
import random
import socket
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import aiohttp
from aiohttp.abc import AbstractResolver, ResolveResult

from src.config import Settings
from src.errors import PermanentError, RetryableError
from src.scraper.html import Page, is_public_address, is_public_url, parse_page
from src.scraper.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

_ATTEMPTS = 3
_MAX_BYTES = 5_000_000
_MAX_REDIRECTS = 5
_MAX_WAIT_S = 60.0
_RETRY_STATUSES = {408, 425, 429, 500, 502, 503, 504}
_REDIRECTS = {301, 302, 303, 307, 308}


class PublicOnlyResolver(AbstractResolver):
    """Looks names up as usual, then refuses a name if any of its addresses is not public.

    aiohttp connects only to the addresses returned here, so the address checked is the address
    used: a second lookup can't swap in a private one.
    """

    def __init__(self) -> None:
        self._inner = aiohttp.ThreadedResolver()

    async def resolve(
        self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET
    ) -> list[ResolveResult]:
        addresses = await self._inner.resolve(host, port, family)
        for address in addresses:
            if not is_public_address(address["host"]):
                raise PermanentError(
                    f"Refusing to fetch a non-public address: {host} is {address['host']}"
                )
        return addresses

    async def close(self) -> None:
        await self._inner.close()


class WebClient:
    def __init__(self, settings: Settings) -> None:
        self._s = settings
        self._limiter = RateLimiter(settings.requests_per_second_per_site)
        self._robots: dict[str, RobotFileParser] = {}
        self._session: aiohttp.ClientSession | None = None

    async def open(self) -> None:
        guarded = not self._s.allow_private_hosts
        self._session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(resolver=PublicOnlyResolver() if guarded else None),
            timeout=aiohttp.ClientTimeout(total=self._s.request_timeout_s),
            headers={"User-Agent": self._s.user_agent},
            # A proxy from the environment would connect to addresses we never see.
            trust_env=not guarded,
        )

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()

    async def fetch(self, url: str) -> Page:
        """Fetch and parse a page. Every hop of a redirect is checked like a fresh URL."""
        for _ in range(_MAX_REDIRECTS + 1):
            if not await self._robots_allow(url):
                raise PermanentError(f"robots.txt asks bots not to fetch {url}")
            status, headers, body = await self._get(url)
            if status in _REDIRECTS and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            if status != 200:
                raise PermanentError(f"{url} returned HTTP {status}")
            kind = headers.get("Content-Type", "text/html").split(";")[0].strip().lower()
            if kind not in ("text/html", "application/xhtml+xml", "text/plain"):
                raise PermanentError(f"{url} is {kind}, not a web page")
            return await asyncio.to_thread(parse_page, body, url)
        raise PermanentError(f"{url} redirects too many times")

    def _check_allowed_host(self, url: str) -> None:
        if not self._s.allow_private_hosts and not is_public_url(url):
            raise PermanentError(f"Refusing to fetch a non-public address: {url}")

    async def _robots_allow(self, url: str) -> bool:
        parts = urlparse(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            rules = RobotFileParser()
            status, _, body = await self._get(f"{root}/robots.txt")
            rules.parse(body.splitlines() if status == 200 else [])
            self._robots[root] = rules
        return self._robots[root].can_fetch(self._s.user_agent, url)

    async def _get(self, url: str) -> tuple[int, dict[str, str], str]:
        assert self._session is not None, "call open() first"
        self._check_allowed_host(url)
        site = urlparse(url).netloc
        wait = 0.0
        problem = ""
        for attempt in range(1, _ATTEMPTS + 1):
            await self._limiter.wait(site, wait)
            try:
                async with self._session.get(url, allow_redirects=False) as resp:
                    if resp.status not in _RETRY_STATUSES:
                        raw = await resp.content.read(_MAX_BYTES + 1)
                        while len(raw) <= _MAX_BYTES and not resp.content.at_eof():
                            raw += await resp.content.read(_MAX_BYTES + 1 - len(raw))
                        if len(raw) > _MAX_BYTES:
                            raise PermanentError(f"{url} is larger than {_MAX_BYTES:,} bytes")
                        body = raw.decode(resp.charset or "utf-8", errors="replace")
                        return resp.status, {k.title(): v for k, v in resp.headers.items()}, body
                    problem = f"HTTP {resp.status}"
                    retry_after = resp.headers.get("Retry-After", "")
            except (TimeoutError, aiohttp.ClientError) as exc:
                problem, retry_after = f"{type(exc).__name__}: {exc}", ""
            wait = random.uniform(0, 2**attempt)
            if retry_after.isdigit():
                wait = max(wait, float(retry_after))
            if wait > _MAX_WAIT_S:
                break
            logger.info("fetch failed", extra={"url": url, "problem": problem})
        raise RetryableError(f"Couldn't fetch {url}: {problem}")

    async def get_json(self, url: str, params: dict[str, str]) -> dict[str, object]:
        """Call a JSON API. Errors name only the URL, so keys in params never reach a log."""
        assert self._session is not None, "call open() first"
        self._check_allowed_host(url)
        await self._limiter.wait(urlparse(url).netloc)
        try:
            async with self._session.get(url, params=params) as resp:
                if resp.status != 200:
                    raise RetryableError(f"{url} returned HTTP {resp.status}")
                data = await resp.json()
        except (TimeoutError, aiohttp.ClientError) as exc:
            raise RetryableError(f"{url} failed: {type(exc).__name__}") from None
        return data if isinstance(data, dict) else {}

"""Async PostgreSQL connection pool backed by asyncpg.

Provides a single application-wide pool with graceful startup / shutdown.
Usage:
    db = DatabasePool()
    await db.open()
    # ... use db.pool ...
    await db.close()
"""

from __future__ import annotations

import logging
from typing import Any

import asyncpg

from src.config import settings

logger = logging.getLogger(__name__)


class DatabasePool:
    """Manages an asyncpg connection pool with lifecycle hooks.

    The pool is lazily created on ``open()`` and destroyed on ``close()``.
    All application code should acquire connections via ``self.pool.acquire()``.
    """

    def __init__(self) -> None:
        self._pool: asyncpg.Pool | None = None

    @property
    def pool(self) -> asyncpg.Pool:
        """Return the live connection pool or raise if not initialised."""
        if self._pool is None:
            raise RuntimeError(
                "DatabasePool is not initialised. Call `await db.open()` first."
            )
        return self._pool

    async def open(self) -> None:
        """Create the connection pool."""
        if self._pool is not None:
            logger.warning("DatabasePool.open() called but pool already exists.")
            return

        logger.info(
            "Opening asyncpg pool",
            extra={
                "host": settings.db_host,
                "port": settings.db_port,
                "db": settings.db_name,
                "min": settings.db_pool_min,
                "max": settings.db_pool_max,
            },
        )
        self._pool = await asyncpg.create_pool(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password,
            database=settings.db_name,
            min_size=settings.db_pool_min,
            max_size=settings.db_pool_max,
            command_timeout=60,
        )
        logger.info("Connection pool opened.")

    async def close(self) -> None:
        """Gracefully drain and close all connections."""
        if self._pool is None:
            return
        await self._pool.close()
        self._pool = None
        logger.info("Connection pool closed.")

    async def execute(self, query: str, *args: Any) -> str:
        """Execute a statement and return the status string."""
        return await self.pool.execute(query, *args)

    async def fetch(self, query: str, *args: Any) -> list[asyncpg.Record]:
        """Execute a query and return all rows."""
        return await self.pool.fetch(query, *args)

    async def fetchrow(self, query: str, *args: Any) -> asyncpg.Record | None:
        """Execute a query and return the first row, or None."""
        return await self.pool.fetchrow(query, *args)

    async def fetchval(self, query: str, *args: Any) -> Any:
        """Execute a query and return a single value."""
        return await self.pool.fetchval(query, *args)

    # ── Context manager support ──────────────────────────────────────────

    async def __aenter__(self) -> "DatabasePool":
        await self.open()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

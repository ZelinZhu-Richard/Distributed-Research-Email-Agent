"""Scraper orchestration engine.

Reads queued ``scrape_targets`` from the database, dispatches them through
the ``ScraperClient``, and persists raw HTML back to the database.  The
engine is intentionally decoupled from parsing logic — it only fetches and
stores raw content.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from src.db.pool import DatabasePool
from src.logging_config import new_trace_id
from src.scraper.client import ScraperClient, ScrapeResult

logger = logging.getLogger(__name__)

# Maximum targets to pull in a single polling cycle.
_BATCH_SIZE = 50


class ScraperEngine:
    """Orchestrates the lifecycle: dequeue → fetch → persist.

    The engine runs as a long-lived ``asyncio.Task`` and can be stopped
    gracefully via ``stop()``.
    """

    def __init__(self, db: DatabasePool, client: ScraperClient) -> None:
        self._db = db
        self._client = client
        self._running = False

    # ── Public API ────────────────────────────────────────────────────────

    async def run_once(self) -> int:
        """Execute a single scrape cycle.

        Returns the number of targets processed (useful for testing).
        """
        trace_id = new_trace_id()
        targets = await self._dequeue_targets(_BATCH_SIZE)

        if not targets:
            logger.debug("No queued targets found.")
            return 0

        logger.info(
            "Processing scrape batch",
            extra={"count": len(targets), "trace_id": trace_id},
        )

        urls = [t["url"] for t in targets]
        results = await self._client.fetch_many(urls)

        # Map URL → result for quick lookup.
        result_map: dict[str, ScrapeResult] = {r.url: r for r in results}

        for target in targets:
            result = result_map[target["url"]]
            await self._persist_result(target["id"], target["url"], result)

        logger.info(
            "Batch complete",
            extra={
                "total": len(targets),
                "succeeded": sum(1 for r in results if r.ok),
                "failed": sum(1 for r in results if not r.ok),
            },
        )
        return len(targets)

    async def run_loop(self, poll_interval_s: float = 5.0) -> None:
        """Continuously poll for new targets until ``stop()`` is called."""
        self._running = True
        logger.info("ScraperEngine loop started.")

        while self._running:
            try:
                processed = await self.run_once()
                if processed == 0:
                    await asyncio.sleep(poll_interval_s)
            except asyncio.CancelledError:
                logger.info("ScraperEngine loop cancelled.")
                break
            except Exception:
                logger.exception("Unhandled error in scrape loop; continuing.")
                await asyncio.sleep(poll_interval_s)

        logger.info("ScraperEngine loop stopped.")

    def stop(self) -> None:
        """Signal the run loop to exit after the current cycle."""
        self._running = False

    # ── Database helpers ──────────────────────────────────────────────────

    async def _dequeue_targets(self, limit: int) -> list[dict[str, Any]]:
        """Atomically claim up to *limit* queued targets.

        Uses ``UPDATE ... RETURNING`` inside a transaction to prevent
        other workers from double-processing the same rows.
        """
        query = """
            UPDATE scrape_targets
            SET    status = 'in_progress', updated_at = NOW()
            WHERE  id IN (
                SELECT id FROM scrape_targets
                WHERE  status = 'queued'
                ORDER  BY created_at ASC
                FOR    UPDATE SKIP LOCKED
                LIMIT  $1
            )
            RETURNING id, url;
        """
        rows = await self._db.fetch(query, limit)
        return [{"id": row["id"], "url": row["url"]} for row in rows]

    async def _persist_result(
        self, target_id: UUID, url: str, result: ScrapeResult
    ) -> None:
        """Update the scrape target row with the fetch outcome."""
        if result.ok:
            await self._db.execute(
                """
                UPDATE scrape_targets
                SET    status = 'completed', updated_at = NOW()
                WHERE  id = $1;
                """,
                target_id,
            )
            # Store raw HTML on a placeholder professor row keyed by URL.
            # The downstream parser will enrich these rows.
            await self._db.execute(
                """
                INSERT INTO professors (university_id, full_name, profile_url, raw_html)
                SELECT st.university_id, 'PENDING_PARSE', st.url, $2
                FROM   scrape_targets st
                WHERE  st.id = $1
                ON CONFLICT (university_id, full_name, department) DO NOTHING;
                """,
                target_id,
                result.html,
            )
            logger.info("Persisted raw HTML", extra={"url": url})
        else:
            new_retry = await self._db.fetchval(
                """
                UPDATE scrape_targets
                SET    status = CASE WHEN retry_count + 1 >= 5 THEN 'failed'::scrape_status
                                     ELSE 'queued'::scrape_status END,
                       retry_count = retry_count + 1,
                       last_error = $2,
                       updated_at = NOW()
                WHERE  id = $1
                RETURNING retry_count;
                """,
                target_id,
                result.error,
            )
            logger.warning(
                "Scrape failed; requeued" if (new_retry or 0) < 5 else "Scrape failed permanently",
                extra={"url": url, "error": result.error, "retry_count": new_retry},
            )

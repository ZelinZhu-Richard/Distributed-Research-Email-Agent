"""Entry point for the Distributed Research Email Agent.

Day 1: Database + async scraper engine.
Day 2: LLM agent pipeline + SMTP email relay.

Bootstraps the database, applies schema, and launches the scraper engine
and agent pipeline as concurrent loops.  The SMTP sender runs on-demand
via a separate script (``scripts/approve.py`` → ``scripts/send.py``) or
can be triggered programmatically.

Usage:
    python -m src.main                  # run scraper + pipeline
    python -m src.main --pipeline-only  # skip scraper, run agents only
    python -m src.main --send           # also send approved emails after pipeline
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
from types import FrameType

from src.config import settings
from src.db.pool import DatabasePool
from src.db.schema import SchemaManager
from src.logging_config import setup_logging
from src.scraper.client import ScraperClient
from src.scraper.engine import ScraperEngine
from src.agents.llm_client import LLMClient
from src.agents.pipeline import AgentPipeline
from src.email.sender import EmailSender

logger = logging.getLogger(__name__)


async def main() -> None:
    """Application lifecycle: init → run → shutdown."""
    parser = argparse.ArgumentParser(description="Research Email Agent")
    parser.add_argument(
        "--pipeline-only",
        action="store_true",
        help="Skip the scraper and only run the LLM agent pipeline.",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="After pipeline completes a cycle, also send approved emails.",
    )
    args = parser.parse_args()

    setup_logging()
    logger.info(
        "Starting Research Email Agent",
        extra={
            "log_level": settings.log_level,
            "pipeline_only": args.pipeline_only,
            "send": args.send,
        },
    )

    async with DatabasePool() as db:
        # Apply all schema migrations (Day 1 + Day 2).
        schema_mgr = SchemaManager(db.pool)
        await schema_mgr.apply()

        # ── Build components ──────────────────────────────────────────
        tasks: list[asyncio.Task[None]] = []

        # Graceful shutdown signal handler.
        engines_to_stop: list[ScraperEngine | AgentPipeline] = []
        loop = asyncio.get_running_loop()

        def _handle_signal(sig: int, frame: FrameType | None = None) -> None:
            logger.info("Received signal %s — shutting down.", sig)
            for engine in engines_to_stop:
                engine.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, _handle_signal, sig)

        # ── Scraper (Day 1) ───────────────────────────────────────────
        scraper_client: ScraperClient | None = None
        if not args.pipeline_only:
            scraper_client = ScraperClient()
            await scraper_client.open()
            scraper_engine = ScraperEngine(db=db, client=scraper_client)
            engines_to_stop.append(scraper_engine)
            tasks.append(
                asyncio.create_task(
                    scraper_engine.run_loop(poll_interval_s=5.0),
                    name="scraper",
                )
            )

        # ── Agent Pipeline (Day 2) ────────────────────────────────────
        llm = LLMClient()
        pipeline = AgentPipeline(db=db, llm=llm)
        engines_to_stop.append(pipeline)
        tasks.append(
            asyncio.create_task(
                pipeline.run_loop(poll_interval_s=10.0),
                name="pipeline",
            )
        )

        # ── Email Sender (Day 2, optional) ────────────────────────────
        if args.send:
            sender = EmailSender(db=db)
            tasks.append(
                asyncio.create_task(
                    _send_loop(sender, poll_interval_s=30.0),
                    name="sender",
                )
            )

        # ── Run until shutdown ────────────────────────────────────────
        try:
            await asyncio.gather(*tasks)
        finally:
            await llm.close()
            if scraper_client is not None:
                await scraper_client.close()

    logger.info("Research Email Agent shut down cleanly.")


async def _send_loop(sender: EmailSender, poll_interval_s: float) -> None:
    """Poll for approved emails and send them."""
    logger.info("Email sender loop started.")
    while True:
        try:
            await sender.send_approved()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in send loop; continuing.")
        await asyncio.sleep(poll_interval_s)


if __name__ == "__main__":
    asyncio.run(main())

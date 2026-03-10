"""Seed script: inserts test universities and faculty directory URLs.

Targets Carnegie Mellon University and Duke University as initial R1 seeds.
Idempotent — safe to run multiple times.

Usage:
    python -m scripts.seed
"""

from __future__ import annotations

import asyncio
import logging

from src.config import settings
from src.db.pool import DatabasePool
from src.db.schema import SchemaManager
from src.logging_config import setup_logging

logger = logging.getLogger(__name__)

# ── Seed Data ──────────────────────────────────────────────────────────────

UNIVERSITIES = [
    {
        "name": "Carnegie Mellon University",
        "domain": "cmu.edu",
        "ranking_tier": "R1",
    },
    {
        "name": "Duke University",
        "domain": "duke.edu",
        "ranking_tier": "R1",
    },
]

SCRAPE_TARGETS: list[dict[str, str]] = [
    # ── Carnegie Mellon ───────────────────────────────────────────────
    {
        "domain": "cmu.edu",
        "url": "https://www.cs.cmu.edu/people/faculty",
        "page_type": "faculty_directory",
    },
    {
        "domain": "cmu.edu",
        "url": "https://www.ri.cmu.edu/people/",
        "page_type": "faculty_directory",
    },
    {
        "domain": "cmu.edu",
        "url": "https://www.ml.cmu.edu/people/core-faculty.html",
        "page_type": "faculty_directory",
    },
    # ── Duke ──────────────────────────────────────────────────────────
    {
        "domain": "duke.edu",
        "url": "https://cs.duke.edu/people/faculty",
        "page_type": "faculty_directory",
    },
    {
        "domain": "duke.edu",
        "url": "https://ece.duke.edu/faculty",
        "page_type": "faculty_directory",
    },
    {
        "domain": "duke.edu",
        "url": "https://biostat.duke.edu/people/faculty",
        "page_type": "faculty_directory",
    },
]


async def seed() -> None:
    """Insert seed data into the database."""
    setup_logging()
    logger.info("Starting seed script.")

    async with DatabasePool() as db:
        # Ensure schema is up to date.
        schema = SchemaManager(db.pool)
        await schema.apply()

        # Insert universities (ON CONFLICT = idempotent).
        for uni in UNIVERSITIES:
            await db.execute(
                """
                INSERT INTO universities (name, domain, ranking_tier)
                VALUES ($1, $2, $3)
                ON CONFLICT (domain) DO UPDATE
                    SET name = EXCLUDED.name,
                        ranking_tier = EXCLUDED.ranking_tier;
                """,
                uni["name"],
                uni["domain"],
                uni["ranking_tier"],
            )
            logger.info("Upserted university", extra={"name": uni["name"]})

        # Insert scrape targets.
        for target in SCRAPE_TARGETS:
            await db.execute(
                """
                INSERT INTO scrape_targets (university_id, url, page_type)
                SELECT u.id, $2, $3
                FROM   universities u
                WHERE  u.domain = $1
                ON CONFLICT (url) DO NOTHING;
                """,
                target["domain"],
                target["url"],
                target["page_type"],
            )
            logger.info("Upserted scrape target", extra={"url": target["url"]})

    logger.info("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed())

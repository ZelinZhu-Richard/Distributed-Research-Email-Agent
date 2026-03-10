"""PostgreSQL DDL management.

Executes idempotent CREATE statements against the target database.
All tables use UUIDs as primary keys (gen_random_uuid()) and carry
created_at / updated_at audit columns with trigger-based auto-update.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import asyncpg

logger = logging.getLogger(__name__)

# ── DDL Statements (idempotent) ───────────────────────────────────────────

_EXTENSIONS = "CREATE EXTENSION IF NOT EXISTS pgcrypto;"

_UPDATED_AT_FUNCTION = """
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

_OUTREACH_STATUS_ENUM = """
DO $$ BEGIN
    CREATE TYPE outreach_status AS ENUM (
        'pending', 'scraped', 'parsed',
        'email_drafted', 'email_sent',
        'replied', 'bounced', 'opted_out'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;
"""

_SCRAPE_STATUS_ENUM = """
DO $$ BEGIN
    CREATE TYPE scrape_status AS ENUM (
        'queued', 'in_progress', 'completed', 'failed'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;
"""

_UNIVERSITIES_TABLE = """
CREATE TABLE IF NOT EXISTS universities (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(256) NOT NULL,
    domain          VARCHAR(256) NOT NULL UNIQUE,
    ranking_tier    VARCHAR(16),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

_PROFESSORS_TABLE = """
CREATE TABLE IF NOT EXISTS professors (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    university_id   UUID NOT NULL REFERENCES universities(id) ON DELETE CASCADE,
    full_name       VARCHAR(512) NOT NULL,
    email           VARCHAR(512),
    department      VARCHAR(256),
    title           VARCHAR(256),
    profile_url     VARCHAR(2048),
    raw_html        TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_professor_university_name UNIQUE (university_id, full_name, department)
);
"""

_RESEARCH_INTERESTS_TABLE = """
CREATE TABLE IF NOT EXISTS research_interests (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    professor_id    UUID NOT NULL REFERENCES professors(id) ON DELETE CASCADE,
    topic           VARCHAR(512) NOT NULL,
    confidence      DOUBLE PRECISION NOT NULL DEFAULT 1.0
                        CHECK (confidence >= 0.0 AND confidence <= 1.0),
    source          VARCHAR(64) NOT NULL DEFAULT 'scraped',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_interest_professor_topic UNIQUE (professor_id, topic)
);
"""

_OUTREACH_TABLE = """
CREATE TABLE IF NOT EXISTS outreach_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    professor_id    UUID NOT NULL REFERENCES professors(id) ON DELETE CASCADE,
    status          outreach_status NOT NULL DEFAULT 'pending',
    email_subject   TEXT,
    email_body      TEXT,
    sent_at         TIMESTAMPTZ,
    opened_at       TIMESTAMPTZ,
    replied_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_outreach_professor UNIQUE (professor_id)
);
"""

_SCRAPE_TARGETS_TABLE = """
CREATE TABLE IF NOT EXISTS scrape_targets (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    university_id   UUID NOT NULL REFERENCES universities(id) ON DELETE CASCADE,
    url             VARCHAR(2048) NOT NULL UNIQUE,
    page_type       VARCHAR(64) NOT NULL DEFAULT 'faculty_directory',
    status          scrape_status NOT NULL DEFAULT 'queued',
    retry_count     INT NOT NULL DEFAULT 0,
    last_error      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_professors_university ON professors(university_id);",
    "CREATE INDEX IF NOT EXISTS idx_research_professor ON research_interests(professor_id);",
    "CREATE INDEX IF NOT EXISTS idx_outreach_status ON outreach_records(status);",
    "CREATE INDEX IF NOT EXISTS idx_scrape_status ON scrape_targets(status);",
    "CREATE INDEX IF NOT EXISTS idx_professors_email ON professors(email) WHERE email IS NOT NULL;",
]

_TRIGGERS = [
    (
        "universities",
        """
        DROP TRIGGER IF EXISTS trg_universities_updated_at ON universities;
        CREATE TRIGGER trg_universities_updated_at
            BEFORE UPDATE ON universities
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """,
    ),
    (
        "professors",
        """
        DROP TRIGGER IF EXISTS trg_professors_updated_at ON professors;
        CREATE TRIGGER trg_professors_updated_at
            BEFORE UPDATE ON professors
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """,
    ),
    (
        "outreach_records",
        """
        DROP TRIGGER IF EXISTS trg_outreach_updated_at ON outreach_records;
        CREATE TRIGGER trg_outreach_updated_at
            BEFORE UPDATE ON outreach_records
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """,
    ),
    (
        "scrape_targets",
        """
        DROP TRIGGER IF EXISTS trg_scrape_targets_updated_at ON scrape_targets;
        CREATE TRIGGER trg_scrape_targets_updated_at
            BEFORE UPDATE ON scrape_targets
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """,
    ),
]


class SchemaManager:
    """Applies database migrations (idempotent DDL) against a connection pool."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def apply(self) -> None:
        """Run all DDL statements inside a transaction."""
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                # Extensions & functions
                await conn.execute(_EXTENSIONS)
                await conn.execute(_UPDATED_AT_FUNCTION)

                # Enums
                await conn.execute(_OUTREACH_STATUS_ENUM)
                await conn.execute(_SCRAPE_STATUS_ENUM)

                # Tables
                await conn.execute(_UNIVERSITIES_TABLE)
                await conn.execute(_PROFESSORS_TABLE)
                await conn.execute(_RESEARCH_INTERESTS_TABLE)
                await conn.execute(_OUTREACH_TABLE)
                await conn.execute(_SCRAPE_TARGETS_TABLE)

                # Indexes
                for idx_stmt in _INDEXES:
                    await conn.execute(idx_stmt)

                # Triggers
                for table_name, trigger_stmt in _TRIGGERS:
                    await conn.execute(trigger_stmt)

        logger.info("Schema applied successfully.")

        # Day 2 migrations run outside a transaction because
        # ALTER TYPE ... ADD VALUE cannot execute inside one.
        await self._apply_day2_migrations()

    async def _apply_day2_migrations(self) -> None:
        """Day 2: add enum values and columns for the agent pipeline.

        ALTER TYPE ... ADD VALUE IF NOT EXISTS is not transactional in
        PostgreSQL, so each statement runs in auto-commit mode via a
        raw connection (not inside a transaction block).
        """
        async with self._pool.acquire() as conn:
            # ── New outreach_status values ────────────────────────────────
            for value in ("pending_review", "approved"):
                await conn.execute(
                    f"ALTER TYPE outreach_status ADD VALUE IF NOT EXISTS '{value}';"
                )

            # ── New columns (idempotent) ──────────────────────────────────
            column_migrations = [
                "ALTER TABLE professors ADD COLUMN IF NOT EXISTS parsed_bio TEXT;",
                "ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS evaluation_score SMALLINT;",
                "ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS evaluation_reasoning TEXT;",
                "ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS reference_paper TEXT;",
                "ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS last_error TEXT;",
            ]
            for stmt in column_migrations:
                await conn.execute(stmt)

        logger.info("Day 2 migrations applied.")

"""Agent orchestration pipeline.

Reads professors with scraped HTML from the database, extracts clean text
via BeautifulSoup, runs the Evaluator Agent, conditionally runs the Writer
Agent, and persists results back to PostgreSQL.

Completely decoupled from the scraper — operates on whatever professor rows
exist with ``raw_html IS NOT NULL``.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from bs4 import BeautifulSoup

from src.config import settings
from src.db.pool import DatabasePool
from src.logging_config import new_trace_id
from src.agents.evaluator import EvaluatorAgent
from src.agents.writer import WriterAgent
from src.agents.models import EvaluationResult, DraftEmail, ProfessorContext, UserProfile
from src.agents.llm_client import LLMClient, LLMError

logger = logging.getLogger(__name__)

_BATCH_SIZE = 20


class AgentPipeline:
    """Orchestrates: dequeue professors → evaluate → draft emails → persist.

    The pipeline is intentionally single-pass: each professor is processed
    exactly once.  Professors that score below the threshold get an
    outreach record with status ``parsed`` and the score recorded.
    High-scoring professors get a draft email with status ``pending_review``.
    """

    def __init__(self, db: DatabasePool, llm: LLMClient) -> None:
        self._db = db
        self._evaluator = EvaluatorAgent(llm)
        self._writer = WriterAgent(llm)
        self._running = False

        self._user_profile = UserProfile(
            full_name=settings.user_full_name,
            email=settings.user_email,
            university=settings.user_university,
            department=settings.user_department,
            degree_level=settings.user_degree_level,
            research_interests=settings.user_research_interests,
        )

    # ── Public API ────────────────────────────────────────────────────────

    async def run_once(self) -> int:
        """Process a single batch of professors.

        Returns the number of professors processed.
        """
        trace_id = new_trace_id()
        professors = await self._dequeue_professors(_BATCH_SIZE)

        if not professors:
            logger.debug("No unprocessed professors found.")
            return 0

        logger.info(
            "Pipeline batch starting",
            extra={"count": len(professors), "trace_id": trace_id},
        )

        tasks = [
            asyncio.create_task(self._process_professor(prof))
            for prof in professors
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        succeeded = sum(1 for r in results if r is True)
        failed = sum(1 for r in results if isinstance(r, BaseException))

        logger.info(
            "Pipeline batch complete",
            extra={"total": len(professors), "succeeded": succeeded, "failed": failed},
        )
        return len(professors)

    async def run_loop(self, poll_interval_s: float = 10.0) -> None:
        """Continuously poll for new professors until ``stop()``."""
        self._running = True
        logger.info("AgentPipeline loop started.")

        while self._running:
            try:
                processed = await self.run_once()
                if processed == 0:
                    await asyncio.sleep(poll_interval_s)
            except asyncio.CancelledError:
                logger.info("AgentPipeline loop cancelled.")
                break
            except Exception:
                logger.exception("Unhandled error in pipeline loop; continuing.")
                await asyncio.sleep(poll_interval_s)

        logger.info("AgentPipeline loop stopped.")

    def stop(self) -> None:
        """Signal the run loop to exit after the current cycle."""
        self._running = False

    # ── Per-professor processing ──────────────────────────────────────────

    async def _process_professor(self, prof: dict[str, Any]) -> bool:
        """Evaluate a single professor and optionally draft an email.

        Returns True on success, raises on failure.
        """
        prof_id: UUID = prof["id"]
        full_name: str = prof["full_name"]
        university_name: str = prof["university_name"]
        raw_html: str = prof["raw_html"]

        logger.info("Processing professor", extra={"professor": full_name, "university": university_name})

        # ── 1. Extract clean text from HTML ───────────────────────────
        bio_text = self._extract_text(raw_html)
        if len(bio_text.strip()) < 50:
            logger.warning(
                "Extracted bio too short; skipping",
                extra={"professor": full_name, "chars": len(bio_text)},
            )
            await self._record_skip(prof_id, "Bio text too short after extraction")
            return True

        # Persist the cleaned bio.
        await self._db.execute(
            "UPDATE professors SET parsed_bio = $2 WHERE id = $1;",
            prof_id,
            bio_text,
        )

        # ── 2. Evaluate alignment ────────────────────────────────────
        try:
            evaluation = await self._evaluator.evaluate(
                professor_bio=bio_text,
                user_research_interests=settings.user_research_interests,
            )
        except LLMError as exc:
            logger.error(
                "Evaluator failed",
                extra={"professor": full_name, "error": str(exc)},
            )
            await self._record_skip(prof_id, f"Evaluator error: {exc}")
            return False

        logger.info(
            "Evaluation result",
            extra={
                "professor": full_name,
                "score": evaluation.alignment_score,
            },
        )

        # ── 3. Below threshold → record score and move on ────────────
        if evaluation.alignment_score < settings.evaluator_score_threshold:
            await self._record_evaluation(prof_id, evaluation, status="parsed")
            return True

        # ── 4. Above threshold → draft email ─────────────────────────
        professor_ctx = ProfessorContext(
            full_name=full_name,
            email=prof.get("email"),
            department=prof.get("department"),
            title=prof.get("title"),
            university_name=university_name,
            profile_url=prof.get("profile_url"),
            bio_text=bio_text,
        )

        try:
            draft = await self._writer.draft(
                professor=professor_ctx,
                user=self._user_profile,
                evaluation_reasoning=evaluation.reasoning,
                notable_papers=evaluation.notable_papers,
            )
        except LLMError as exc:
            logger.error(
                "Writer failed",
                extra={"professor": full_name, "error": str(exc)},
            )
            # Still record the evaluation even if writing fails.
            await self._record_evaluation(prof_id, evaluation, status="parsed")
            return False

        # ── 5. Persist the draft ─────────────────────────────────────
        await self._record_draft(prof_id, evaluation, draft)
        logger.info(
            "Draft queued for review",
            extra={"professor": full_name, "subject": draft.subject},
        )
        return True

    # ── HTML extraction ───────────────────────────────────────────────────

    @staticmethod
    def _extract_text(html: str) -> str:
        """Strip HTML tags and extract readable text via BeautifulSoup.

        Removes script/style elements and collapses whitespace.
        """
        soup = BeautifulSoup(html, "lxml")

        # Remove non-visible elements.
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)

        # Collapse runs of blank lines.
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)

    # ── Database helpers ──────────────────────────────────────────────────

    async def _dequeue_professors(self, limit: int) -> list[dict[str, Any]]:
        """Find professors with raw HTML that have no outreach record yet.

        Uses ``FOR UPDATE SKIP LOCKED`` for worker-safe dequeuing.
        """
        query = """
            SELECT p.id,
                   p.full_name,
                   p.email,
                   p.department,
                   p.title,
                   p.profile_url,
                   p.raw_html,
                   u.name AS university_name
            FROM   professors p
            JOIN   universities u ON u.id = p.university_id
            WHERE  p.raw_html IS NOT NULL
              AND  NOT EXISTS (
                       SELECT 1 FROM outreach_records o WHERE o.professor_id = p.id
                   )
            ORDER  BY p.created_at ASC
            LIMIT  $1
            FOR    UPDATE OF p SKIP LOCKED;
        """
        rows = await self._db.fetch(query, limit)
        return [dict(row) for row in rows]

    async def _record_evaluation(
        self,
        professor_id: UUID,
        evaluation: EvaluationResult,
        *,
        status: str,
    ) -> None:
        """Insert an outreach record with the evaluation score."""
        await self._db.execute(
            """
            INSERT INTO outreach_records
                (professor_id, status, evaluation_score, evaluation_reasoning)
            VALUES ($1, $2::outreach_status, $3, $4)
            ON CONFLICT (professor_id) DO UPDATE
                SET status              = EXCLUDED.status,
                    evaluation_score    = EXCLUDED.evaluation_score,
                    evaluation_reasoning = EXCLUDED.evaluation_reasoning;
            """,
            professor_id,
            status,
            evaluation.alignment_score,
            evaluation.reasoning,
        )

    async def _record_draft(
        self,
        professor_id: UUID,
        evaluation: EvaluationResult,
        draft: DraftEmail,
    ) -> None:
        """Insert an outreach record with evaluation + email draft."""
        await self._db.execute(
            """
            INSERT INTO outreach_records
                (professor_id, status, evaluation_score, evaluation_reasoning,
                 reference_paper, email_subject, email_body)
            VALUES ($1, 'pending_review'::outreach_status, $2, $3, $4, $5, $6)
            ON CONFLICT (professor_id) DO UPDATE
                SET status              = EXCLUDED.status,
                    evaluation_score    = EXCLUDED.evaluation_score,
                    evaluation_reasoning = EXCLUDED.evaluation_reasoning,
                    reference_paper     = EXCLUDED.reference_paper,
                    email_subject       = EXCLUDED.email_subject,
                    email_body          = EXCLUDED.email_body;
            """,
            professor_id,
            evaluation.alignment_score,
            evaluation.reasoning,
            draft.reference_paper,
            draft.subject,
            draft.body,
        )

    async def _record_skip(self, professor_id: UUID, reason: str) -> None:
        """Record a skip (too-short bio or unrecoverable error)."""
        await self._db.execute(
            """
            INSERT INTO outreach_records
                (professor_id, status, evaluation_reasoning)
            VALUES ($1, 'parsed'::outreach_status, $2)
            ON CONFLICT (professor_id) DO NOTHING;
            """,
            professor_id,
            reason,
        )

"""A durable job queue in Postgres, safe for any number of workers.

Claiming a job *writes* ``running`` plus a lease to the row. A row lock alone isn't enough:
it disappears when its transaction ends, long before a slow model call finishes. If a worker
dies, its lease expires and another worker takes over. Each claim gets a fresh token, so the
slow first worker can't then overwrite the second one's result.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from src.db.pool import Database

# Lower runs first, so people already in progress finish before new ones start.
PRIORITY = {"deliver": 0, "compose": 1, "assess": 2, "research": 3, "scan": 4}
NEXT_STAGE = {
    "found": "research", "researched": "assess", "selected": "compose", "ready": "deliver",
}  # fmt: skip


@dataclass(frozen=True)
class Job:
    id: UUID
    kind: str
    target_id: UUID
    attempts: int
    token: UUID


class JobQueue:
    def __init__(self, db: Database, lease_s: int) -> None:
        self._db = db
        self._lease = timedelta(seconds=lease_s)

    async def enqueue(self, kind: str, target_id: UUID, *, again: bool = False) -> None:
        """Queue a job. ``again`` re-runs one that already finished or died."""
        await self._db.execute(
            """
            INSERT INTO jobs (kind, target_id, priority) VALUES ($1, $2, $3)
            ON CONFLICT (kind, target_id) DO UPDATE
                SET status = 'queued', attempts = 0, run_after = now(), last_error = NULL
                WHERE $4 AND jobs.status <> 'running'
            """,
            kind, target_id, PRIORITY[kind], again,
        )  # fmt: skip

    async def repair(self) -> None:
        """Recreate any hand-off lost to a crash between two stages. Run once at startup."""
        await self._db.execute(
            """
            INSERT INTO jobs (kind, target_id, priority)
            SELECT next.kind, c.id, next.priority
            FROM contacts c JOIN unnest($1::text[], $2::text[], $3::int[])
                AS next(status, kind, priority) ON next.status = c.status
            ON CONFLICT (kind, target_id) DO UPDATE
                SET status = 'queued', attempts = 0, run_after = now() WHERE jobs.status = 'done'
            """,
            list(NEXT_STAGE), list(NEXT_STAGE.values()),
            [PRIORITY[k] for k in NEXT_STAGE.values()],
        )  # fmt: skip

    async def claim(self, kinds: Sequence[str]) -> Job | None:
        row = await self._db.fetchrow(
            """
            UPDATE jobs
            SET status = 'running', attempts = attempts + 1,
                lease_token = gen_random_uuid(), leased_until = now() + $2
            WHERE id = (
                SELECT id FROM jobs
                WHERE kind = ANY($1)
                  AND ((status = 'queued' AND run_after <= now())
                    OR (status = 'running' AND leased_until < now()))
                ORDER BY priority, created_at
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING id, kind, target_id, attempts, lease_token
            """,
            list(kinds), self._lease,
        )  # fmt: skip
        if row is None:
            return None
        return Job(row["id"], row["kind"], row["target_id"], row["attempts"], row["lease_token"])

    async def done(self, job: Job) -> None:
        await self._finish(job, "status = 'done', last_error = NULL")

    async def dead(self, job: Job, error: str) -> None:
        await self._finish(job, "status = 'dead', last_error = $3", error)

    async def retry(self, job: Job, delay_s: float, error: str) -> None:
        await self._finish(
            job,
            "status = 'queued', run_after = now() + $4, last_error = $3",
            error,
            timedelta(seconds=delay_s),
        )

    async def release(self, job: Job, delay_s: float = 0, reason: str = "") -> None:
        """Put a job back without counting the attempt."""
        await self._finish(
            job,
            "status = 'queued', attempts = attempts - 1, run_after = now() + $4, last_error = $3",
            reason,
            timedelta(seconds=delay_s),
        )

    async def _finish(self, job: Job, change: str, *args: object) -> None:
        await self._db.execute(
            f"UPDATE jobs SET {change} WHERE id = $1 AND lease_token = $2 AND status = 'running'",
            job.id,
            job.token,
            *args,
        )

    async def seconds_until_next(self, kinds: Sequence[str]) -> float | None:
        """Time until something becomes claimable; None if nothing is waiting."""
        value = await self._db.fetchval(
            """
            SELECT min(extract(epoch FROM
                CASE status WHEN 'queued' THEN run_after ELSE leased_until END - now()))
            FROM jobs WHERE kind = ANY($1) AND status IN ('queued', 'running')
            """,
            list(kinds),
        )
        return None if value is None else max(0.0, float(value))

"""Runs jobs until there is nothing left to do."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Sequence

from src.app import App
from src.config import Mode
from src.errors import DeferredError, FatalError, PermanentError, RetryableError
from src.logging_config import trace_id
from src.queue import Job
from src.stages.compose import compose
from src.stages.deliver import deliver, select_people
from src.stages.research import assess, research
from src.stages.scan import scan

logger = logging.getLogger(__name__)

_MAX_IDLE_S = 90.0


class Worker:
    def __init__(self, app: App, mode: Mode) -> None:
        self._app = app
        self._mode = mode
        self._stopping = asyncio.Event()
        self._tasks: set[asyncio.Task[None]] = set()
        self._fatal: FatalError | None = None
        self.kinds: tuple[str, ...] = ("scan", "research", "assess", "compose")
        if mode != "preview":
            self.kinds += ("deliver",)

    def stop(self) -> None:
        """First call: finish what's in progress. Second call: drop it."""
        if self._stopping.is_set():
            for task in self._tasks:
                task.cancel()
        self._stopping.set()

    async def run(self) -> None:
        await self._app.queue.repair()
        while not self._stopping.is_set():
            await self._drain(self.kinds)
            if self._stopping.is_set() or await select_people(self._app) == 0:
                break
        if self._fatal:
            raise self._fatal

    async def _drain(self, kinds: Sequence[str]) -> None:
        queue, limit = self._app.queue, self._app.settings.concurrency
        while not self._stopping.is_set():
            while len(self._tasks) < limit and (job := await queue.claim(kinds)):
                task = asyncio.create_task(self._execute(job))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
            if self._tasks:
                await asyncio.wait(self._tasks, return_when=asyncio.FIRST_COMPLETED)
                continue
            delay = await queue.seconds_until_next(kinds)
            if delay is None or delay > _MAX_IDLE_S:
                break
            try:
                await asyncio.wait_for(self._stopping.wait(), delay + 0.05)
            except TimeoutError:
                pass
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _execute(self, job: Job) -> None:
        trace_id.set(f"{job.kind}:{str(job.target_id)[:8]}")
        s, queue = self._app.settings, self._app.queue
        try:
            if job.attempts > s.max_attempts:
                raise PermanentError("It kept crashing partway through")
            async with asyncio.timeout(s.lease_s * 0.8):
                await self._handle(job)
            await queue.done(job)
        except asyncio.CancelledError:
            await asyncio.shield(queue.release(job))
            raise
        except FatalError as exc:
            self._fatal = self._fatal or exc
            self._stopping.set()
            await queue.release(job, reason=str(exc))
        except DeferredError as exc:
            await queue.release(job, exc.seconds, str(exc))
        except PermanentError as exc:
            await self._give_up(job, str(exc))
        except Exception as exc:
            if not isinstance(exc, (RetryableError, TimeoutError)):
                logger.exception("unexpected error")
            reason = str(exc) or type(exc).__name__
            if job.attempts >= s.max_attempts:
                await self._give_up(job, reason)
            else:
                delay = s.retry_base_s * 2 ** (job.attempts - 1) * random.uniform(0.5, 1.5)
                await queue.retry(job, delay, reason)

    async def _handle(self, job: Job) -> None:
        if job.kind == "deliver":
            await deliver(self._app, job.target_id, self._mode)
        else:
            handlers = {"scan": scan, "research": research, "assess": assess, "compose": compose}
            await handlers[job.kind](self._app, job.target_id)

    async def _give_up(self, job: Job, reason: str) -> None:
        await self._app.queue.dead(job, reason)
        if job.kind == "scan":
            await self._app.db.execute(
                "UPDATE sources SET error = $2 WHERE id = $1", job.target_id, reason
            )
        else:
            await self._app.db.execute(
                """
                UPDATE contacts SET status = 'needs_attention', status_reason = $2
                WHERE id = $1 AND status NOT IN ('sent', 'in_drafts', 'bounced', 'dropped')
                """,
                job.target_id,
                reason,
            )

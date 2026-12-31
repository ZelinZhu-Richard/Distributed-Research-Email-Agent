import asyncio
from uuid import uuid4

from src.queue import JobQueue


async def test_two_workers_never_share_a_job(db):
    """V1 bug: a worker starting a moment later redid the first one's work."""
    queue = JobQueue(db, lease_s=60)
    for _ in range(20):
        await queue.enqueue("assess", uuid4())
    seen = []

    async def worker():
        while job := await queue.claim(["assess"]):
            seen.append(job.id)
            await asyncio.sleep(0.005)
            await queue.done(job)

    await asyncio.gather(*(worker() for _ in range(4)))
    assert len(seen) == len(set(seen)) == 20


async def test_dead_workers_job_is_taken_over_and_the_ghost_cannot_interfere(db):
    queue = JobQueue(db, lease_s=0)
    await queue.enqueue("assess", uuid4())
    ghost = await queue.claim(["assess"])
    await asyncio.sleep(0.01)
    heir = await JobQueue(db, lease_s=60).claim(["assess"])
    assert heir.id == ghost.id and heir.attempts == 2

    await queue.done(ghost)
    assert await db.fetchval("SELECT status FROM jobs") == "running"
    await queue.done(heir)
    assert await db.fetchval("SELECT status FROM jobs") == "done"


async def test_release_does_not_cost_an_attempt(db):
    queue = JobQueue(db, lease_s=60)
    await queue.enqueue("assess", uuid4())
    await queue.release(await queue.claim(["assess"]))
    assert (await queue.claim(["assess"])).attempts == 1


async def test_enqueue_twice_is_one_job_unless_asked_again(db):
    queue = JobQueue(db, lease_s=60)
    target = uuid4()
    await queue.enqueue("assess", target)
    await queue.enqueue("assess", target)
    await queue.done(await queue.claim(["assess"]))
    await queue.enqueue("assess", target)
    assert await queue.claim(["assess"]) is None
    await queue.enqueue("assess", target, again=True)
    assert await queue.claim(["assess"])


async def test_migrating_twice_is_harmless(db):
    await db.migrate()

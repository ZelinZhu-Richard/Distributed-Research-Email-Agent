"""Choose who gets an email, and get it to them at most once."""

from __future__ import annotations

import json
from collections import Counter
from datetime import timedelta
from typing import Any
from uuid import UUID

from src.app import App
from src.config import Mode
from src.contacts import load_contact, set_status
from src.errors import DeferredError, FatalError, MaybeSentError, NotSentError, RejectedError
from src.mailer import build_message

_LOCK = 7_301_002
_HOUR = 3600.0

# A failed delivery reached nobody, so it doesn't use up a slot.
_RECENT = """
    SELECT organization_id, started_at > now() - interval '1 day' AS today
    FROM deliveries
    WHERE status <> 'failed' AND contact_id <> $2
      AND started_at > now() - greatest($1::interval, interval '1 day')
"""


async def select_people(app: App) -> int:
    """Pick the best people to write to within the limits. Returns how many were picked."""
    s = app.settings
    async with app.db.pool.acquire() as conn, conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock($1)", _LOCK)
        recent = await conn.fetch(_RECENT, timedelta(days=s.org_window_days), UUID(int=0))
        pending = await conn.fetch(
            "SELECT organization_id FROM contacts WHERE status IN ('selected', 'ready')"
        )
        used = Counter(r["organization_id"] for r in (*recent, *pending))
        slots = s.max_per_day - sum(r["today"] for r in recent) - len(pending)
        candidates = await conn.fetch(
            """
            SELECT id, organization_id FROM contacts WHERE status = 'assessed'
            ORDER BY added_by_hand DESC, fit_score DESC, created_at
            """
        )
        chosen: list[UUID] = []
        for c in candidates:
            if len(chosen) >= slots:
                break
            if used[c["organization_id"]] < s.max_per_org:
                used[c["organization_id"]] += 1
                chosen.append(c["id"])
        # Only people still waiting: you may have dropped someone since the query above.
        picked = await conn.fetch(
            """
            UPDATE contacts SET status = 'selected'
            WHERE id = ANY($1) AND status = 'assessed' RETURNING id
            """,
            chosen,
        )
        still_waiting = {r["id"] for r in picked}
        chosen = [contact_id for contact_id in chosen if contact_id in still_waiting]
    for contact_id in chosen:
        await app.queue.enqueue("compose", contact_id, again=True)
    return len(chosen)


def choose_route(app: App, c: Any, mode: Mode) -> tuple[str, str | None]:
    """Auto mode sends only when we're sure of the address and the fit; the rest become drafts."""
    if mode != "auto":
        return "draft", None
    if not c["email"]:
        return "draft", "no email address found"
    if c["email_trust"] == "unmatched":
        return "draft", "the address doesn't clearly belong to them"
    if not c["added_by_hand"] and (c["fit_score"] or 0) < app.settings.auto_min_fit:
        return "draft", f"fit {c['fit_score']} is below the auto-send minimum"
    return "auto", None


async def _begin(app: App, c: Any, route: str) -> bool:
    """Record the attempt *before* acting, so a crash can't lead to a second email."""
    s = app.settings
    async with app.db.pool.acquire() as conn, conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock($1)", _LOCK)
        # Re-read under the lock: 'drop' or another worker may have got here first.
        status = await conn.fetchval(
            "SELECT status FROM contacts WHERE id = $1 FOR UPDATE", c["id"]
        )
        if status != "ready":
            return False
        previous = await conn.fetchrow("SELECT * FROM deliveries WHERE contact_id = $1", c["id"])
        if previous and (previous["status"], previous["route"]) == ("started", "auto"):
            await conn.execute(
                "UPDATE deliveries SET status = 'unknown' WHERE contact_id = $1", c["id"]
            )
            await conn.execute(
                "UPDATE contacts SET status = 'needs_attention', status_reason = $2 WHERE id = $1",
                c["id"], "A crash interrupted sending. Check your Sent folder before retrying.",
            )  # fmt: skip
            return False
        if previous and previous["status"] in ("done", "unknown"):
            return False

        recent = await conn.fetch(_RECENT, timedelta(days=s.org_window_days), c["id"])
        if sum(r["today"] for r in recent) >= s.max_per_day:
            raise DeferredError(_HOUR, f"Reached the limit of {s.max_per_day} a day")
        here = sum(r["organization_id"] == c["organization_id"] for r in recent)
        if here >= s.max_per_org:
            raise DeferredError(24 * _HOUR, f"Already wrote to {here} people at {c['org_name']}")
        await conn.execute(
            """
            INSERT INTO deliveries (contact_id, organization_id, route, status)
            VALUES ($1, $2, $3, 'started')
            ON CONFLICT (contact_id) DO UPDATE
                SET route = $3, status = 'started', error = NULL, started_at = now()
            """,
            c["id"], c["organization_id"], route,
        )  # fmt: skip
    return True


async def _end(app: App, contact_id: UUID, delivery: str, contact: str, note: str | None) -> None:
    async with app.db.pool.acquire() as conn, conn.transaction():
        await conn.execute(
            "UPDATE deliveries SET status = $2, error = $3 WHERE contact_id = $1",
            contact_id, delivery, note,
        )  # fmt: skip
        await conn.execute(
            "UPDATE contacts SET status = $2, status_reason = $3 WHERE id = $1",
            contact_id, contact, note,
        )  # fmt: skip


async def deliver(app: App, contact_id: UUID, mode: Mode) -> None:
    c = await load_contact(app.db, contact_id)
    if c is None or c["status"] != "ready" or mode == "preview":
        return
    if c["email"] and await app.db.fetchval(
        "SELECT 1 FROM suppressions WHERE email = $1", c["email"].lower()
    ):
        await set_status(app.db, contact_id, "dropped", "On your do-not-contact list")
        return

    m = await app.db.fetchrow("SELECT * FROM messages WHERE contact_id = $1", contact_id)
    route, why_draft = choose_route(app, c, mode)
    if route == "auto" and json.loads(m["problems"]):
        route, why_draft = "draft", "the draft didn't pass its checks"
    if not await _begin(app, c, route):
        return
    message = build_message(
        settings=app.settings,
        profile=app.profile,
        contact_id=contact_id,
        to_name=c["full_name"],
        to_email=c["email"],
        subject=m["subject"],
        body=m["body"],
    )
    if route == "draft":
        await app.mailer.save_draft(message)
        note = why_draft or (None if c["email"] else "no email address found")
        await _end(app, contact_id, "done", "in_drafts", note)
        return
    try:
        await app.mailer.send(message)
    except (NotSentError, FatalError) as exc:
        await _end(app, contact_id, "failed", "ready", str(exc))
        raise
    except RejectedError as exc:
        await _end(app, contact_id, "failed", "bounced", str(exc))
        return
    except MaybeSentError as exc:
        reason = f"{exc}. Check your Sent folder before retrying."
        await _end(app, contact_id, "unknown", "needs_attention", reason)
        return
    await _end(app, contact_id, "done", "sent", None)

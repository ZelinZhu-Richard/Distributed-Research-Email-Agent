"""What you can do to your list. The command line and the dashboard both call these."""

from __future__ import annotations

from typing import Any

from src.config import Settings
from src.contacts import save_contact, save_org
from src.db.pool import Database
from src.errors import FatalError
from src.profile import load_playbooks, load_profile
from src.queue import JobQueue

STATUS_LABELS = {
    "sent": "Sent",
    "in_drafts": "In Gmail drafts",
    "ready": "Written, waiting to deliver",
    "selected": "Being written",
    "assessed": "Good fit, waiting for a slot",
    "researched": "Researched",
    "found": "Found",
    "needs_attention": "Needs your attention",
    "bounced": "Bounced",
    "not_a_fit": "Not a fit",
    "dropped": "Dropped",
}


class MaybeAlreadySentError(FatalError):
    """Retrying could email someone twice, so the person must say it wasn't sent."""


def check_kind(settings: Settings, kind: str) -> None:
    kinds = load_playbooks(settings.playbook_dir)
    if kind not in kinds:
        raise FatalError(f"Unknown kind {kind!r}. Choose from: {', '.join(kinds)}")


async def find_person(db: Database, name: str) -> Any:
    rows = await db.fetch(
        """
        SELECT c.*, o.name AS org_name FROM contacts c
        JOIN organizations o ON o.id = c.organization_id
        WHERE position(lower($1) IN lower(c.full_name)) > 0 OR lower(c.email) = lower($1)
        """,
        name,
    )
    if not rows:
        raise FatalError(f"Nobody matches {name!r}")
    if len(rows) > 1:
        options = ", ".join(f"{r['full_name']} ({r['org_name']})" for r in rows[:8])
        raise FatalError(f"{name!r} matches several people: {options}")
    return rows[0]


async def add_person(settings: Settings, db: Database, row: dict[str, str | None]) -> bool:
    """Add someone and queue their research. False if they were already on the list."""
    kind, name = row.get("kind") or "", " ".join((row.get("name") or "").split())
    check_kind(settings, kind)
    if not name:
        raise FatalError("Every person needs a name")
    url, org, email = row.get("url"), row.get("org"), row.get("email")
    goal = row.get("goal")
    if goal and not load_profile(settings.profile_path).goals_for(kind, goal):
        raise FatalError(f"profile.yaml has no goal called {goal!r}")
    if not (url or org):
        raise FatalError(f"{name}: give a URL or an organization")
    if email and email.count("@") != 1:
        raise FatalError(f"{name}: {email!r} isn't an email address")
    org_id = await save_org(db, name=org, url=url)
    contact_id = await save_contact(
        db, org_id=org_id, kind=kind, name=name, added_by_hand=True,
        title=row.get("title"), email=email, email_trust="by_hand" if email else None,
        profile_url=url, notes=row.get("notes"), goal_id=goal,
    )  # fmt: skip
    if contact_id:
        await JobQueue(db, settings.lease_s).enqueue("research", contact_id)
    return contact_id is not None


async def queue_scan(
    settings: Settings, db: Database, url: str, kind: str, org: str | None
) -> None:
    check_kind(settings, kind)
    org_id = await save_org(db, name=org, url=url)
    source_id = await db.fetchval(
        """
        INSERT INTO sources (organization_id, url, kind) VALUES ($1, $2, $3)
        ON CONFLICT (url) DO UPDATE SET kind = $3, error = NULL RETURNING id
        """,
        org_id, url, kind,
    )  # fmt: skip
    await JobQueue(db, settings.lease_s).enqueue("scan", source_id, again=True)


async def retry_person(settings: Settings, db: Database, c: Any, *, not_sent: bool) -> None:
    if c["status"] not in ("needs_attention", "not_a_fit"):
        raise FatalError(f"{c['full_name']} is '{STATUS_LABELS[c['status']]}'; nothing to retry")
    # 'started' in auto mode means sending was cut off, so the email may have gone out too.
    maybe_sent = await db.fetchval(
        """
        SELECT status = 'unknown' OR (status = 'started' AND route = 'auto')
        FROM deliveries WHERE contact_id = $1
        """,
        c["id"],
    )
    if maybe_sent and not not_sent:
        raise MaybeAlreadySentError(f"{c['full_name']} may already have your email.")
    await db.execute("DELETE FROM deliveries WHERE contact_id = $1", c["id"])
    await db.execute(
        """
        UPDATE contacts SET status = 'found', status_reason = NULL, added_by_hand = TRUE
        WHERE id = $1
        """,
        c["id"],
    )
    await JobQueue(db, settings.lease_s).enqueue("research", c["id"], again=True)


async def draft_anyway(settings: Settings, db: Database, c: Any) -> None:
    failed = await db.fetchval(
        "SELECT jsonb_array_length(problems) FROM messages WHERE contact_id = $1", c["id"]
    )
    if c["status"] != "needs_attention" or not failed:
        raise FatalError(f"{c['full_name']} doesn't have a draft that failed its checks")
    await db.execute("UPDATE contacts SET status = 'ready' WHERE id = $1", c["id"])
    await JobQueue(db, settings.lease_s).enqueue("deliver", c["id"], again=True)


async def drop_person(db: Database, c: Any) -> None:
    if c["email"]:
        await db.execute(
            "INSERT INTO suppressions (email) VALUES (lower($1)) ON CONFLICT DO NOTHING", c["email"]
        )
    await db.execute(
        "UPDATE contacts SET status = 'dropped', status_reason = 'You dropped them' WHERE id = $1",
        c["id"],
    )

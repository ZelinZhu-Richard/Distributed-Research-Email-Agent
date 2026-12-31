"""Read up on one person, then judge whether contacting them makes sense."""

from __future__ import annotations

import logging
from uuid import UUID

from pydantic import BaseModel, field_validator

from src.app import App
from src.contacts import load_contact, load_sources, set_status
from src.errors import PermanentError, RetryableError
from src.llm import DATA_RULE, as_data
from src.scraper.html import email_matches_name
from src.scraper.papers import recent_papers

logger = logging.getLogger(__name__)

_MAX_CHARS = 12_000
_MIN_CHARS = 150


async def research(app: App, contact_id: UUID) -> None:
    c = await load_contact(app.db, contact_id)
    if c is None or c["status"] != "found":
        return

    urls = [c["profile_url"]] if c["profile_url"] else []
    homepage = f"https://{c['domain']}/"
    if c["kind"] != "professor" and "." in c["domain"]:
        urls.append(homepage)
    found: list[tuple[str, str]] = []
    emails: set[str] = set()
    problems: list[str] = []
    for url in dict.fromkeys(urls):
        try:
            page = await app.web.fetch(url)
        except (PermanentError, RetryableError) as exc:
            if isinstance(exc, RetryableError) and not (url == homepage and found):
                raise
            problems.append(str(exc))
            continue
        if page.text:
            found.append((url, page.text[:_MAX_CHARS]))
        emails |= {e for e in page.emails if email_matches_name(e, c["full_name"])}

    key = app.settings.openalex_api_key.get_secret_value()
    if c["kind"] == "professor" and key:
        try:
            papers = await recent_papers(app.web, key, c["full_name"], c["domain"], c["org_name"])
            if papers:
                found.append(("https://openalex.org", papers))
        except RetryableError as exc:
            logger.warning("papers lookup failed", extra={"error": str(exc)})

    if sum(len(text) for _, text in found) + len(c["notes"] or "") < _MIN_CHARS:
        detail = "; ".join(problems) or "no profile page"
        raise PermanentError(f"Not enough to go on ({detail}). Add notes or a better link.")

    async with app.db.pool.acquire() as conn, conn.transaction():
        # Re-read under a lock: you may have dropped them while their page was loading.
        status = await conn.fetchval(
            "SELECT status FROM contacts WHERE id = $1 FOR UPDATE", contact_id
        )
        if status != "found":
            return
        await conn.execute("DELETE FROM evidence WHERE contact_id = $1", contact_id)
        await conn.executemany(
            "INSERT INTO evidence (contact_id, source_id, url, content) VALUES ($1, $2, $3, $4)",
            [(contact_id, f"THEM:{i}", url, text) for i, (url, text) in enumerate(found, 1)],
        )
        if c["email"] is None and len(emails) == 1:
            email = emails.pop()
            twin = await conn.fetchval(
                "SELECT full_name FROM contacts WHERE lower(email) = $1 AND id <> $2",
                email, contact_id,
            )  # fmt: skip
            if twin:
                await conn.execute(
                    "UPDATE contacts SET status = 'not_a_fit', status_reason = $2 WHERE id = $1",
                    contact_id, f"Same person as {twin}, who is already listed",
                )  # fmt: skip
                return
            await conn.execute(
                "UPDATE contacts SET email = $2, email_trust = 'matched' WHERE id = $1",
                contact_id, email,
            )  # fmt: skip
        await conn.execute("UPDATE contacts SET status = 'researched' WHERE id = $1", contact_id)
    await app.queue.enqueue("assess", contact_id, again=True)


class Fit(BaseModel):
    reason: str
    score: int

    @field_validator("score")
    @classmethod
    def _clamp(cls, value: int) -> int:
        return min(10, max(1, value))


async def judge_fit(
    app: App, *, kind: str, name: str, about: str, goal_id: str | None = None
) -> Fit | None:
    """Score a person against your goals. None means you have no goal for this kind of person."""
    goals = app.profile.goals_for(kind, goal_id)
    if not goals:
        return None
    wants = "\n".join(f"- {g.want} Good fit: {g.good_fit or 'not specified'}" for g in goals)
    mine = "\n".join(f"- {text}" for text in app.profile.sources().values())
    return await app.llm.ask(
        Fit,
        system=(
            f"Judge whether this {kind} is worth a personal email from the sender. {DATA_RULE}\n"
            "Give the reason first, then a score from 1 to 10:\n"
            "9-10: their current work directly overlaps with a goal, and the sender has done "
            "something relevant to it\n"
            "7-8: a clear, specific connection\n"
            "4-6: the same broad field only\n"
            "1-3: no real connection, or clearly not open to this\n"
            "Being well known is not a reason. Use only what is written here. When unsure, score "
            "lower."
        ),
        prompt=(
            f"What the sender wants:\n{wants}\n\nWhat the sender has done:\n{mine}\n\n"
            f"The {kind}: {name}\n" + as_data("about_them", about)
        ),
        smart=False,
    )


async def assess(app: App, contact_id: UUID) -> None:
    c = await load_contact(app.db, contact_id)
    if c is None or c["status"] != "researched":
        return
    sources = await load_sources(app.db, c)
    about = f"{c['title'] or c['kind']} at {c['org_name']}\n\n" + "\n\n".join(sources.values())
    fit = await judge_fit(
        app, kind=c["kind"], name=c["full_name"], about=about, goal_id=c["goal_id"]
    )
    if fit is None:
        raise PermanentError(f"profile.yaml has no goal for a {c['kind']}")
    await app.db.execute(
        "UPDATE contacts SET fit_score = $2, fit_reason = $3 WHERE id = $1",
        contact_id, fit.score, fit.reason,
    )  # fmt: skip
    wanted = c["added_by_hand"] or fit.score >= app.settings.min_fit
    await set_status(app.db, contact_id, "assessed" if wanted else "not_a_fit", fit.reason)

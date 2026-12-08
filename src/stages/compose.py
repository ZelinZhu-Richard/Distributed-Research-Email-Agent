"""Decide what to ask this particular person, write the email, and fact-check it."""

from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from src.app import App
from src.checks import URL, Draft, Rules, check_draft
from src.contacts import load_contact, load_sources, set_status
from src.errors import PermanentError, RetryableError
from src.llm import DATA_RULE, as_data
from src.profile import Goal
from src.scraper.html import normalize

logger = logging.getLogger(__name__)

_ROUNDS = 3


class Plan(BaseModel):
    """The thinking behind one email."""

    hook_source_id: str
    hook_quote: str
    angle: str
    goal_id: str
    ask: str
    fact_ids: list[str]


class Review(BaseModel):
    """An independent reader's objections."""

    unsupported: list[str]


def _render(sources: dict[str, str]) -> str:
    return "\n\n".join(as_data("source", f"id: {k}\n{v}") for k, v in sources.items())


def _retry_note(problems: list[str]) -> str:
    if not problems:
        return ""
    return "\n\nYour last attempt had these problems. Fix all of them:\n- " + "\n- ".join(problems)


def _plan_problems(
    plan: Plan, goals: list[Goal], them: dict[str, str], me: dict[str, str]
) -> list[str]:
    problems = []
    if plan.goal_id not in {g.id for g in goals}:
        problems.append(f"goal_id must be one of: {', '.join(g.id for g in goals)}.")
    if plan.hook_source_id not in them:
        problems.append(f"hook_source_id must be one of: {', '.join(them)}.")
    elif not plan.hook_quote.strip() or normalize(plan.hook_quote) not in normalize(
        them[plan.hook_source_id]
    ):
        problems.append("hook_quote must be copied word for word from that source.")
    unknown = [f for f in plan.fact_ids if f not in me]
    if unknown or not 1 <= len(plan.fact_ids) <= 3:
        problems.append(f"fact_ids must be one to three of: {', '.join(me)}.")
    return problems


async def make_plan(app: App, c: Any, them: dict[str, str]) -> tuple[Plan, Goal]:
    goals = app.profile.goals_for(c["kind"], c["goal_id"])
    if not goals:
        raise PermanentError(f"profile.yaml has no goal for a {c['kind']}")
    me = app.profile.sources()
    menu = "\n".join(
        f"- {g.id}: wants: {g.want} Usual ask: {g.ask} Good fit: {g.good_fit or 'anyone suitable'}"
        for g in goals
    )
    problems: list[str] = []
    for _ in range(2):
        plan = await app.llm.ask(
            Plan,
            system=(
                f"Plan one short, personal email. Don't write it yet. {DATA_RULE}\n\n"
                "Choose, for this person specifically:\n"
                "- hook: the most interesting concrete thing about their current work that "
                "connects to something the sender has really done. Quote it exactly.\n"
                "- angle: one sentence on why that connection is worth the reader's time\n"
                "- goal_id: whichever of the sender's goals this person is best placed to help "
                "with\n"
                "- ask: the usual ask for that goal, adapted to this person's role and work. Keep "
                "it as small and as gentle as the original or more so, phrase it as something the "
                "reader may decline, and never promise anything the goal doesn't mention.\n"
                "- fact_ids: one to three facts about the sender that matter to this reader\n"
                "NOTES, if present, come from the sender and outrank everything else."
            ),
            prompt=(
                f"Recipient: {c['full_name']}, {c['title'] or c['kind']} at {c['org_name']}\n\n"
                f"About the recipient:\n{_render(them)}\n\n"
                f"The sender's goals:\n{menu}\n\n"
                f"Facts about the sender:\n{_render(me)}" + _retry_note(problems)
            ),
            smart=True,
        )
        problems = _plan_problems(plan, goals, them, me)
        if not problems:
            return plan, next(g for g in goals if g.id == plan.goal_id)
    raise RetryableError("Couldn't settle on a plan: " + " ".join(problems))


async def _write(
    app: App, c: Any, plan: Plan, sources: dict[str, str], problems: list[str]
) -> Draft:
    p = app.profile
    book = app.playbooks[c["kind"]]
    return await app.llm.ask(
        Draft,
        system=(
            f"Write one email from {p.name}, in the first person. {DATA_RULE}\n\n"
            f"How to write to a {c['kind']}:\n{book.guidance}\n\n"
            f"The sender's voice: {p.voice or 'plain, warm and humble'}\n\n"
            "Rules:\n"
            f"- At most {book.max_words} words, and shorter is better.\n"
            "- Be humble and polite. Ask, never demand or assume a yes; make the request easy "
            "to decline, and thank the reader for their time.\n"
            "- State only facts found in the sources. This applies to the sender as much as to "
            "the recipient: never invent skills, courses, results or experience.\n"
            "- Having read something is a fact too. Don't claim to have used, tried, watched or "
            "followed anything unless a source says so.\n"
            "- Start with the greeting. Stop after the last sentence: the sign-off is added "
            "automatically.\n"
            "- List every factual statement in `claims`. `text` is copied exactly from your body; "
            "`quote` is copied exactly from the source that proves it."
        ),
        prompt=(
            f"Recipient: {c['full_name']}, {c['title'] or c['kind']} at {c['org_name']}\n"
            f"Hook: {plan.hook_quote}\nAngle: {plan.angle}\nAsk: {plan.ask}\n\n"
            f"Sources:\n{_render(sources)}" + _retry_note(problems)
        ),
        smart=True,
    )


async def _review(app: App, c: Any, draft: Draft, sources: dict[str, str], goal: Goal) -> list[str]:
    """A second reader who sees the email and sources but not the writer's reasoning."""
    review = await app.llm.ask(
        Review,
        system=(
            f"Fact-check an email before it is sent. {DATA_RULE}\n"
            "List each statement of fact, about the recipient or the sender, that the sources "
            "don't support: invented experience, exaggeration, work credited to the wrong person, "
            "a paper or product described wrongly, or a claim to have read or used something "
            "that no source mentions. Say briefly what is wrong with each.\n"
            "Opinions, questions, polite wishes and the request itself are not facts. Return an "
            "empty list if everything is supported."
        ),
        prompt=(
            f"Recipient: {c['full_name']}, {c['title'] or c['kind']} at {c['org_name']}\n"
            f"What the sender wants: {goal.want} {goal.ask}\n\nSources:\n{_render(sources)}\n\n"
            + as_data("email", f"Subject: {draft.subject}\n\n{draft.body}")
        ),
        smart=True,
    )
    return [f"Unsupported: {u}" for u in review.unsupported]


async def compose(app: App, contact_id: UUID) -> None:
    c = await load_contact(app.db, contact_id)
    if c is None or c["status"] != "selected":
        return
    if c["kind"] not in app.playbooks:
        raise PermanentError(f"There is no playbook for a {c['kind']}")

    them = await load_sources(app.db, c)
    plan, goal = await make_plan(app, c, them)
    me = app.profile.sources()
    sources = {**them, **{k: me[k] for k in dict.fromkeys(["ME:intro", *plan.fact_ids])}}
    links = URL.findall("\n".join([*me.values(), app.profile.sign_off]))
    rules = Rules(
        recipient=c["full_name"],
        max_words=app.playbooks[c["kind"]].max_words,
        sources=sources,
        allowed_numbers_in=f"{goal.want} {goal.ask} {c['title'] or ''} {c['org_name']}",
        allowed_links=frozenset(u.rstrip(".,;:!?/") for u in links),
        never_say=tuple(app.profile.never_say),
    )

    problems: list[str] = []
    for _ in range(_ROUNDS):
        draft = await _write(app, c, plan, sources, problems)
        problems = check_draft(draft, rules) or await _review(app, c, draft, sources, goal)
        if not problems:
            break

    await app.db.execute(
        """
        INSERT INTO messages (contact_id, goal_id, ask, angle, subject, body, claims, problems)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON CONFLICT (contact_id) DO UPDATE SET
            goal_id = $2, ask = $3, angle = $4, subject = $5, body = $6, claims = $7,
            problems = $8, written_at = now()
        """,
        contact_id, plan.goal_id, plan.ask, plan.angle, draft.subject.strip(), draft.body.strip(),
        json.dumps([x.model_dump() for x in draft.claims]), json.dumps(problems),
    )  # fmt: skip
    if problems:
        await set_status(
            app.db,
            contact_id,
            "needs_attention",
            "The draft failed its checks: " + " ".join(problems),
        )
        return
    await set_status(app.db, contact_id, "ready")
    await app.queue.enqueue("deliver", contact_id, again=True)

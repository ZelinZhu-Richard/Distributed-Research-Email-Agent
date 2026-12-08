"""Sample people for showing the dashboard without API keys. Everyone here is made up.

The sample lives in its own database, so it never mixes with your real list.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import asyncpg

from src.config import Settings
from src.db.pool import Database
from src.errors import FatalError

DEMO_DB = "research_agent_demo"

_TOOL = (
    "I built an open-source tool that checks whether forecast intervals stay honest "
    "when data drifts"
)
_INTRO = "I'm a second-year statistics student at Example University"
_LAB = "I spent six months in a campus lab cleaning sensor data and writing its analysis pipeline"
_RESEARCH_ASK = (
    "Whether they might be open to a short chat about research opportunities in their group "
    "for summer 2027."
)
_INTERNSHIP_ASK = (
    "Whether they might be open to a short chat about helping their team in summer 2027."
)

_ORGS = {
    "northgate": ("Northgate University, Statistics", "stats.northgate.example.edu"),
    "riverbend": ("Riverbend Institute of Technology", "cs.riverbend.example.edu"),
    "larkspur": ("Larkspur Data", "larkspur.example.com"),
    "quill": ("Quillfeather Labs", "quillfeather.example.com"),
    "harwick": ("Harwick College, History", "history.harwick.example.edu"),
}

_PEOPLE: list[dict[str, Any]] = [
    {
        "name": "Maya Lindqvist",
        "org": "northgate",
        "kind": "professor",
        "title": "Associate Professor of Statistics",
        "status": "sent",
        "fit": 9,
        "fit_reason": (
            "Her group keeps forecast intervals valid under distribution shift, close to what "
            "your tool checks, and she is recruiting summer students."
        ),
        "page": (
            "Maya Lindqvist is an Associate Professor of Statistics. Her group develops conformal "
            "prediction methods that keep forecast intervals valid when the data distribution "
            "shifts over time. Recent work includes adaptive conformal inference for energy "
            "demand forecasting. She is recruiting undergraduate researchers for summer projects."
        ),
        "delivery": "auto",
        "goal": "summer-research",
        "angle": "Her group's work on intervals under drift is close to what your tool checks.",
        "ask": _RESEARCH_ASK,
        "subject": "Your work on forecast intervals under drift",
        "body": (
            "Dear Professor Lindqvist,\n\n"
            f"{_INTRO}. Your group's work on conformal prediction methods that keep forecast "
            "intervals valid when the data distribution shifts over time caught my interest. "
            f"On a much smaller scale, {_TOOL}: https://example.com/forecasting\n\n"
            "Your page mentions that you are recruiting undergraduate researchers for summer "
            "projects. If you have a moment, would you be open to a short chat about whether "
            "there might be a place for me in your group in summer 2027? I would completely "
            "understand if your schedule doesn't allow it.\n\n"
            "Thank you very much for your time."
        ),
        "claims": [
            (_INTRO, "ME:intro", _INTRO),
            (
                "conformal prediction methods that keep forecast intervals valid when the data "
                "distribution shifts over time",
                "THEM:1",
                "conformal prediction methods that keep forecast intervals valid when the data "
                "distribution shifts over time",
            ),
            (_TOOL, "ME:forecasting-project", _TOOL),
            (
                "you are recruiting undergraduate researchers for summer projects",
                "THEM:1",
                "She is recruiting undergraduate researchers for summer projects.",
            ),
        ],
    },
    {
        "name": "Tomás Okafor",
        "org": "riverbend",
        "kind": "professor",
        "title": "Assistant Professor of Computer Science",
        "status": "in_drafts",
        "fit": 8,
        "fit_reason": (
            "His 2026 paper measures how fast prediction intervals stop being reliable, a "
            "question close to the one your tool looks at."
        ),
        "page": (
            "Tomás Okafor is an Assistant Professor of Computer Science. His 2026 paper, "
            "Calibration Drift in Deployed Forecasters, measures how quickly prediction intervals "
            "lose coverage after deployment. He teaches the graduate course on reliable machine "
            "learning."
        ),
        "delivery": "draft",
        "goal": "paper-question",
        "angle": "Ask one small question about his paper that bears on your tool.",
        "ask": "Whether they might have a moment to answer one question about their method.",
        "subject": "A small question about your calibration drift paper",
        "body": (
            "Dear Professor Okafor,\n\n"
            f"{_INTRO}. Your paper, Calibration Drift in Deployed Forecasters, measures how "
            "quickly prediction intervals lose coverage after deployment, and it raised a "
            "question I haven't been able to answer on my own.\n\n"
            "In your measurements, were the forecasters recalibrated on a fixed schedule, or "
            f"only once drift was detected? I ask because {_TOOL}, and I would like to learn "
            "the right way to set it up.\n\n"
            "I know how busy you must be, so please don't feel any obligation to reply. If you "
            "do have a spare moment, I would be very grateful.\n\n"
            "Thank you for your time."
        ),
        "claims": [
            (_INTRO, "ME:intro", _INTRO),
            (
                "Calibration Drift in Deployed Forecasters",
                "THEM:1",
                "His 2026 paper, Calibration Drift in Deployed Forecasters",
            ),
            (
                "measures how quickly prediction intervals lose coverage after deployment",
                "THEM:1",
                "measures how quickly prediction intervals lose coverage after deployment",
            ),
            (_TOOL, "ME:forecasting-project", _TOOL),
        ],
    },
    {
        "name": "Priya Raman",
        "org": "larkspur",
        "kind": "founder",
        "title": "Co-founder and CTO",
        "status": "in_drafts",
        "fit": 8,
        "fit_reason": (
            "A 14-person team building drift monitoring: small, and close to what you've built."
        ),
        "page": (
            "Larkspur Data builds monitoring for machine learning models in production. Our team "
            "of 14 engineers helps companies catch data drift before it breaks their forecasts. "
            "Priya Raman, co-founder and CTO, previously led forecasting infrastructure at a "
            "logistics company."
        ),
        "delivery": "draft",
        "goal": "startup-internship",
        "angle": "Her team works on the problem your small tool touches.",
        "ask": _INTERNSHIP_ASK,
        "subject": "A student interested in drift monitoring",
        "body": (
            "Hi Priya,\n\n"
            "Larkspur's work helping companies catch data drift before it breaks their forecasts "
            f"really resonated with me. On a much smaller scale, {_TOOL}. {_LAB}.\n\n"
            "I'm still a student and have a lot to learn, but if I could ever be useful to your "
            "team in summer 2027, would you be open to a short chat? No worries at all if the "
            "timing isn't right.\n\n"
            "Thank you for your time."
        ),
        "claims": [
            (
                "catch data drift before it breaks their forecasts",
                "THEM:1",
                "helps companies catch data drift before it breaks their forecasts",
            ),
            (_TOOL, "ME:forecasting-project", _TOOL),
            (_LAB, "ME:lab-work", _LAB),
        ],
    },
    {
        "name": "Kenji Watanabe",
        "org": "quill",
        "kind": "founder",
        "title": "Founder",
        "status": "ready",
        "fit": 9,
        "fit_reason": "Building forecasting tools for small retailers with a team of six.",
        "page": (
            "Quillfeather Labs makes demand forecasting simple for independent retailers. We are "
            "a team of six, and every forecast we ship comes with an interval you can trust. "
            "Founder Kenji Watanabe started the company after running his family's bookshop."
        ),
        "goal": "startup-internship",
        "angle": "Their promise of trustworthy intervals is close to what your tool checks.",
        "ask": _INTERNSHIP_ASK,
        "subject": "A student interested in trustworthy forecast intervals",
        "body": (
            "Hi Kenji,\n\n"
            "Quillfeather's promise that every forecast you ship comes with an interval you can "
            f"trust stood out to me. As a student, {_TOOL}, so it's a problem I care about.\n\n"
            "If it would ever be helpful, would you be open to a short chat about whether I "
            "could help your team in summer 2027? I understand completely if not.\n\n"
            "Thank you for your time."
        ),
        "claims": [
            (
                "every forecast you ship comes with an interval you can trust",
                "THEM:1",
                "every forecast we ship comes with an interval you can trust",
            ),
            (_TOOL, "ME:forecasting-project", _TOOL),
        ],
    },
    {
        "name": "Helen Ashby",
        "org": "northgate",
        "kind": "professor",
        "title": "Professor of Statistics",
        "status": "needs_attention",
        "fit": 8,
        "fit_reason": "Works on sequential testing for streaming data, close to drift detection.",
        "page": (
            "Helen Ashby is a Professor of Statistics. She studies sequential hypothesis tests "
            "for streaming data, including methods that detect change points as data arrives."
        ),
        "goal": "summer-research",
        "angle": "Her change-point work relates to the drift your tool looks for.",
        "ask": _RESEARCH_ASK,
        "subject": "Your work on change-point detection",
        "body": (
            "Dear Professor Ashby,\n\n"
            f"{_INTRO}. Your work on sequential hypothesis tests for streaming data, which you "
            "have pursued since 2019, including methods that detect change points as data "
            f"arrives, caught my interest. On a much smaller scale, {_TOOL}.\n\n"
            "If you have a moment, would you be open to a short chat about whether there might "
            "be a place for me in your group in summer 2027? I would completely understand if "
            "not.\n\n"
            "Thank you for your time."
        ),
        "claims": [
            (_INTRO, "ME:intro", _INTRO),
            (
                "sequential hypothesis tests for streaming data",
                "THEM:1",
                "She studies sequential hypothesis tests for streaming data",
            ),
            (
                "methods that detect change points as data arrives",
                "THEM:1",
                "methods that detect change points as data arrives",
            ),
            (_TOOL, "ME:forecasting-project", _TOOL),
        ],
        "problems": ["These numbers aren't in any source: 2019."],
    },
    {
        "name": "Daniel Cho",
        "org": "riverbend",
        "kind": "professor",
        "title": "Associate Professor of Computer Science",
        "status": "assessed",
        "fit": 7,
        "fit_reason": (
            "Works on anomaly detection in time series. Related to drift, but less to "
            "forecast intervals."
        ),
    },
    {
        "name": "Ana Sousa",
        "org": "riverbend",
        "kind": "professor",
        "title": "Assistant Professor of Computer Science",
        "status": "researched",
    },
    {
        "name": "Leo Martins",
        "org": "northgate",
        "kind": "professor",
        "title": "Lecturer in Statistics",
        "status": "found",
    },
    {
        "name": "Ruth Abernathy",
        "org": "harwick",
        "kind": "professor",
        "title": "Professor of History",
        "status": "not_a_fit",
        "fit": 3,
        "fit_reason": "Studies medieval trade records; nothing connects to forecasting.",
    },
]


async def use_demo_database(settings: Settings) -> None:
    """Point settings at the sample database and example profile, creating the database once."""
    settings.db_name = DEMO_DB
    settings.profile_path = Path("profile.example.yaml")
    try:
        conn = await asyncpg.connect(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password.get_secret_value(),
            database="postgres",
        )
    except (OSError, asyncpg.PostgresError) as exc:
        raise FatalError(f"Can't reach Postgres ({exc}). Try: docker compose up -d") from exc
    try:
        if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", DEMO_DB):
            await conn.execute(f'CREATE DATABASE "{DEMO_DB}"')
    finally:
        await conn.close()


async def fill(db: Database) -> None:
    """Add the sample people, unless the sample database already has people in it."""
    if await db.fetchval("SELECT count(*) FROM contacts"):
        return
    now = datetime.now(UTC)
    async with db.pool.acquire() as conn, conn.transaction():
        orgs = {
            key: await conn.fetchval(
                "INSERT INTO organizations (name, domain) VALUES ($1, $2) RETURNING id",
                name,
                domain,
            )
            for key, (name, domain) in _ORGS.items()
        }
        source = await conn.fetchval(
            "INSERT INTO sources (organization_id, url, kind) VALUES ($1, $2, 'professor') "
            "RETURNING id",
            orgs["northgate"], f"https://{_ORGS['northgate'][1]}/people",
        )  # fmt: skip
        for age, p in enumerate(_PEOPLE):
            when = now - timedelta(minutes=7 * age + 3)
            slug = p["name"].split()[-1].lower()
            url = f"https://{_ORGS[p['org']][1]}/people/{slug}"
            email = f"{slug}@{_ORGS[p['org']][1]}" if "page" in p else None
            contact = await conn.fetchval(
                """
                INSERT INTO contacts (organization_id, source_id, kind, full_name, title, email,
                    email_trust, profile_url, fit_score, fit_reason, status, status_reason,
                    created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $13)
                RETURNING id
                """,
                orgs[p["org"]], source, p["kind"], p["name"], p["title"], email,
                "matched" if email else None, url, p.get("fit"), p.get("fit_reason"),
                p["status"], _reason(p), when,
            )  # fmt: skip
            if "page" not in p:
                continue
            await conn.execute(
                "INSERT INTO evidence (contact_id, source_id, url, content) "
                "VALUES ($1, $2, $3, $4)",
                contact, "THEM:1", url, p["page"],
            )  # fmt: skip
            claims = [{"text": t, "source_id": s, "quote": q} for t, s, q in p["claims"]]
            await conn.execute(
                """
                INSERT INTO messages (contact_id, goal_id, ask, angle, subject, body, claims,
                    problems, written_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                contact, p["goal"], p["ask"], p["angle"], p["subject"], p["body"],
                json.dumps(claims), json.dumps(p.get("problems", [])), when,
            )  # fmt: skip
            if "delivery" in p:
                await conn.execute(
                    """
                    INSERT INTO deliveries (contact_id, organization_id, route, status, started_at)
                    VALUES ($1, $2, $3, 'done', $4)
                    """,
                    contact, orgs[p["org"]], p["delivery"], when,
                )  # fmt: skip


def _reason(p: dict[str, Any]) -> str | None:
    if p.get("problems"):
        return "The draft failed its checks: " + " ".join(p["problems"])
    return p.get("fit_reason") if p["status"] in ("assessed", "not_a_fit") else None

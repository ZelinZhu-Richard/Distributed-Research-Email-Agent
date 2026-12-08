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

_SIGN_OFF = "Best,\nJordan Example\nhttps://example.com"
_TOOL = (
    "I built an open-source tool that checks whether forecast intervals stay honest "
    "when data drifts"
)
_INTRO = "I'm a second-year statistics student at Example University"
_LAB = "spent six months in a campus lab cleaning sensor data and writing its analysis pipeline"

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
            "Her group keeps forecast intervals valid under distribution shift, which is the "
            "exact failure your tool tests for, and she is recruiting summer students."
        ),
        "page": (
            "Maya Lindqvist is an Associate Professor of Statistics. Her group develops conformal "
            "prediction methods that keep forecast intervals valid when the data distribution "
            "shifts over time. Recent work includes adaptive conformal inference for energy "
            "demand forecasting. She is recruiting undergraduate researchers for summer projects."
        ),
        "delivery": "auto",
        "goal": "summer-research",
        "angle": "Her lab fixes the drift problem that your tool detects.",
        "ask": "A 15-minute call about joining their group for summer 2027.",
        "subject": "Forecast intervals under drift",
        "body": (
            "Dear Professor Lindqvist,\n\n"
            "Your group develops conformal prediction methods that keep forecast intervals valid "
            "when the data distribution shifts. I've been working on the same problem from the "
            f"other side. {_INTRO}, and {_TOOL}: https://example.com/forecasting\n\n"
            "Your page says you are recruiting undergraduate researchers for summer projects. "
            "Would you have 15 minutes for a call about joining your group for summer 2027?\n\n"
            f"{_SIGN_OFF}"
        ),
        "claims": [
            (
                "conformal prediction methods that keep forecast intervals valid when the data "
                "distribution shifts",
                "THEM:1",
                "conformal prediction methods that keep forecast intervals valid when the data "
                "distribution shifts over time",
            ),
            (_INTRO, "ME:intro", _INTRO),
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
            "question your tool can answer on real data."
        ),
        "page": (
            "Tomás Okafor is an Assistant Professor of Computer Science. His 2026 paper, "
            "Calibration Drift in Deployed Forecasters, measures how quickly prediction intervals "
            "lose coverage after deployment. He teaches the graduate course on reliable machine "
            "learning."
        ),
        "delivery": "draft",
        "goal": "paper-question",
        "angle": "Ask one precise question his paper leaves open.",
        "ask": "Answer one specific question about their method by email.",
        "subject": "A question about Calibration Drift in Deployed Forecasters",
        "body": (
            "Dear Professor Okafor,\n\n"
            "I read Calibration Drift in Deployed Forecasters, which measures how quickly "
            f"prediction intervals lose coverage after deployment. {_TOOL}, and your results "
            "raised a question I couldn't settle on my own.\n\n"
            "When you measured the loss of coverage, did the forecasters recalibrate on a fixed "
            "schedule, or only after drift was detected? A one-line answer would help me a lot.\n\n"
            f"{_SIGN_OFF}"
        ),
        "claims": [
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
            "A 14-person team building drift monitoring: small enough to need help, and close "
            "to what you've built."
        ),
        "page": (
            "Larkspur Data builds monitoring for machine learning models in production. Our team "
            "of 14 engineers helps companies catch data drift before it breaks their forecasts. "
            "Priya Raman, co-founder and CTO, previously led forecasting infrastructure at a "
            "logistics company."
        ),
        "delivery": "draft",
        "goal": "startup-internship",
        "angle": "You've built a small version of the thing they sell.",
        "ask": "A 15-minute call about helping their team in summer 2027.",
        "subject": "Drift monitoring, summer 2027",
        "body": (
            "Hi Priya,\n\n"
            "Larkspur helps companies catch data drift before it breaks their forecasts. That's "
            "the failure I built my own small tool around: it checks whether forecast intervals "
            f"stay honest when data drifts. I also {_LAB}.\n\n"
            "Would you have 15 minutes for a call about helping your team in summer 2027?\n\n"
            f"{_SIGN_OFF}"
        ),
        "claims": [
            (
                "catch data drift before it breaks their forecasts",
                "THEM:1",
                "helps companies catch data drift before it breaks their forecasts",
            ),
            (
                "it checks whether forecast intervals stay honest when data drifts",
                "ME:forecasting-project",
                "checks whether forecast intervals stay honest when data drifts",
            ),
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
        "angle": "Their promise of trustworthy intervals is what your tool checks.",
        "ask": "A 15-minute call about helping their team in summer 2027.",
        "subject": "Checking the intervals you ship",
        "body": (
            "Hi Kenji,\n\n"
            "Quillfeather says every forecast you ship comes with an interval you can trust. "
            f"{_TOOL}, so I'd love to help test that promise as you grow.\n\n"
            "Would you have 15 minutes for a call about helping your team in summer 2027?\n\n"
            f"{_SIGN_OFF}"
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
        "angle": "Change-point detection is the first step your tool depends on.",
        "ask": "A 15-minute call about joining their group for summer 2027.",
        "subject": "Change points and forecast intervals",
        "body": (
            "Dear Professor Ashby,\n\n"
            "You have studied sequential hypothesis tests for streaming data since 2019, "
            f"including methods that detect change points as data arrives. {_TOOL}.\n\n"
            "Would you have 15 minutes for a call about joining your group for summer 2027?\n\n"
            f"{_SIGN_OFF}"
        ),
        "claims": [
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

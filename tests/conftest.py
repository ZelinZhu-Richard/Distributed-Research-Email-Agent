"""Tests use a real Postgres, a real local web server, and a scripted stand-in for Claude."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from email.message import EmailMessage
from typing import Any

import asyncpg
import pytest
from aiohttp import web
from pydantic import SecretStr

from src.app import App
from src.checks import Claim, Draft
from src.config import Settings
from src.db.pool import Database
from src.errors import FatalError
from src.profile import Profile, load_playbooks
from src.queue import JobQueue
from src.scraper.client import WebClient
from src.stages.compose import Plan, Review
from src.stages.research import Fit
from src.stages.scan import FoundPerson, People

TEST_DB = "research_agent_test"

PROFILE = {
    "name": "Jordan Example",
    "intro": "I'm a second-year statistics student at Example University.",
    "sign_off": "Best,\nJordan Example\nhttps://jordan.example.com",
    "never_say": ["passionate about"],
    "facts": [
        {
            "id": "tool",
            "text": "I built an open-source tool that checks forecast intervals under drift.",
            "link": "https://jordan.example.com/tool",
        },
        {"id": "lab", "text": "I cleaned sensor data in a campus lab."},
    ],
    "goals": [
        {
            "id": "summer-research",
            "for": ["professor"],
            "want": "A research position in summer 2027.",
            "ask": "A 15-minute call about joining their group.",
        },
        {
            "id": "internship",
            "for": ["founder"],
            "want": "An engineering internship at a small team.",
            "ask": "A 15-minute chat about whether they need help.",
        },
    ],
}


class FakeLLM:
    """Plays Claude. Override any answer with ``llm.on[OutputType] = function(prompt)``."""

    def __init__(self) -> None:
        self.calls = 0
        self.log: list[tuple[str, str, str]] = []
        self.limit = 10_000
        self.on: dict[type, Callable[[str], Any]] = {
            People: lambda prompt: People(people=[]),
            Fit: lambda prompt: Fit(reason="Overlap.", score=9),
            Plan: self._plan,
            Draft: lambda prompt: good_draft(prompt),
            Review: lambda prompt: Review(unsupported=[]),
        }

    async def ask(self, output: type, *, system: str, prompt: str, smart: bool) -> Any:
        if self.calls >= self.limit:
            raise FatalError("budget")
        self.calls += 1
        self.log.append((output.__name__, system, prompt))
        answer = self.on[output](prompt)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def count(self, name: str) -> int:
        return sum(n == name for n, _, _ in self.log)

    def prompts(self, name: str) -> list[str]:
        return [p for n, _, p in self.log if n == name]

    @staticmethod
    def _plan(prompt: str) -> Plan:
        founder = "internship:" in prompt
        return Plan(
            hook_source_id="THEM:1",
            hook_quote="uncertainty in forecasts",
            angle="Shared problem.",
            goal_id="internship" if founder else "summer-research",
            ask="Whether you need help." if founder else "A 15-minute call.",
            fact_ids=["ME:tool"],
        )


def good_draft(prompt: str) -> Draft:
    name = prompt.split("Recipient: ")[1].split(",")[0]
    return Draft(
        subject="Your work on forecasts",
        body=(
            f"Dear {name},\n\nYour work on uncertainty in forecasts caught my eye. "
            "I built an open-source tool for this.\n\nCould we talk for 15 minutes?"
        ),
        claims=[
            Claim(
                text="Your work on uncertainty in forecasts",
                source_id="THEM:1",
                quote="uncertainty in forecasts",
            ),
            Claim(
                text="I built an open-source tool",
                source_id="ME:tool",
                quote="I built an open-source tool",
            ),
        ],
    )


class FakeMailer:
    def __init__(self) -> None:
        self.drafts: list[EmailMessage] = []
        self.sent: list[EmailMessage] = []
        self.fail: Callable[[EmailMessage], Exception | None] = lambda m: None

    async def check(self) -> None: ...

    async def save_draft(self, message: EmailMessage) -> None:
        if error := self.fail(message):
            raise error
        self.drafts.append(message)

    async def send(self, message: EmailMessage) -> None:
        if error := self.fail(message):
            raise error
        self.sent.append(message)


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "db_host": os.environ.get("RA_DB_HOST", "localhost"),
        "db_name": TEST_DB,
        "anthropic_api_key": SecretStr("test"),
        "gmail_address": "jordan@gmail.com",
        "gmail_app_password": SecretStr("abcd efgh ijkl mnop"),
        "openalex_api_key": SecretStr(""),
        "delivery_mode": "draft",
        "allow_private_hosts": True,
        "requests_per_second_per_site": 1000,
        "retry_base_s": 0.01,
        "max_per_org": 10,
    }
    return Settings(_env_file=None, **{**values, **overrides})  # type: ignore[call-arg]


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[Database]:
    admin = await asyncpg.connect(
        host=settings.db_host,
        user=settings.db_user,
        password=settings.db_password.get_secret_value(),
        database="postgres",
    )
    await admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
    await admin.execute(f"CREATE DATABASE {TEST_DB}")
    await admin.close()
    database = await Database.connect(settings)
    await database.migrate()
    yield database
    await database.close()


@pytest.fixture
async def site() -> AsyncIterator[Any]:
    """A web server. Fill ``site.pages['/path']`` with HTML or a full Response."""

    class Site:
        pages: dict[str, Any] = {}
        hits: list[str] = []
        url = ""

    s = Site()
    s.pages, s.hits = {}, []

    async def handle(request: web.Request) -> web.StreamResponse:
        s.hits.append(request.path_qs)
        page = s.pages.get(request.path_qs, s.pages.get(request.path))
        if page is None:
            return web.Response(status=404)
        if callable(page):
            page = page()
        if isinstance(page, str):
            return web.Response(text=page, content_type="text/html")
        return page  # type: ignore[no-any-return]

    server = web.Application()
    server.router.add_get("/{tail:.*}", handle)
    runner = web.AppRunner(server)
    await runner.setup()
    tcp = web.TCPSite(runner, "127.0.0.1", 0)
    await tcp.start()
    port = runner.addresses[0][1]
    s.url = f"http://127.0.0.1:{port}"
    yield s
    await runner.cleanup()


@pytest.fixture
async def web_client(settings: Settings) -> AsyncIterator[WebClient]:
    client = WebClient(settings)
    await client.open()
    yield client
    await client.close()


@pytest.fixture
def app(settings: Settings, db: Database, web_client: WebClient) -> App:
    return App(
        settings=settings,
        db=db,
        queue=JobQueue(db, settings.lease_s),
        profile=Profile.model_validate(PROFILE),
        playbooks=load_playbooks(settings.playbook_dir),
        llm=FakeLLM(),
        web=web_client,
        mailer=FakeMailer(),
    )


def person(name: str, **extra: Any) -> FoundPerson:
    values = {"title": "Professor", "is_wanted": True, "email": None, "profile_url": None}
    return FoundPerson(full_name=name, **{**values, **extra})

"""The dashboard: what it shows, what it lets you do, and whom it refuses."""

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from src.checks import URL, Claim, Draft, Rules, check_draft, summarize_checks
from src.profile import load_playbooks, load_profile
from src.web.demo import DemoRun, fill
from src.web.server import Run, make_app
from tests.test_pipeline import BIO


@pytest.fixture
async def dashboard(app, settings, db):
    settings.profile_path = Path("profile.example.yaml")

    @asynccontextmanager
    async def open_app(s, d):
        yield app

    run = Run(settings, db, open_app)
    client = TestClient(TestServer(make_app(settings, db, run)))
    await client.start_server()
    yield client
    await run.close()
    await client.close()


async def finished(dashboard):
    for _ in range(200):
        state = await (await dashboard.get("/api/state")).json()
        if not state["run"]["running"]:
            return state
        await asyncio.sleep(0.05)
    raise AssertionError("the run never finished")


async def test_add_someone_run_a_preview_and_read_their_email(dashboard, site):
    site.pages["/ada"] = BIO.format("Ada Lovelace")
    person = {"name": "Ada Lovelace", "kind": "professor", "url": site.url + "/ada", "org": "U"}
    assert await (await dashboard.post("/api/people", json=person)).json() == {"added": True}

    assert (await dashboard.post("/api/run", json={"mode": "preview"})).status == 200
    state = await finished(dashboard)
    assert state["run"]["error"] is None and state["run"]["claude_calls"] > 0
    [ada] = state["people"]
    assert (ada["status"], ada["has_email"]) == ("ready", True)

    detail = await (await dashboard.get(f"/api/people/{ada['id']}")).json()
    message = detail["message"]
    assert message["subject"] and message["problems"] == []
    assert all(claim["text"] in message["body"] for claim in message["claims"])
    assert {check["state"] for check in message["checks"]} == {"passed"}
    page = detail["sources"]["THEM:1"]
    assert page["url"] == site.url + "/ada" and "uncertainty in forecasts" in page["text"]
    assert detail["sources"]["ME:intro"]["label"] == "Your profile"


async def test_other_websites_cannot_use_it(dashboard, db):
    page = await dashboard.get("/")
    assert page.status == 200
    assert "script-src 'self'" in page.headers["Content-Security-Policy"]

    port = dashboard.server.port
    rebound = await dashboard.get("/api/state", headers={"Host": f"evil.example:{port}"})
    assert rebound.status == 403
    cross_site = await dashboard.post(
        "/api/run", json={"mode": "preview"}, headers={"Origin": "https://evil.example"}
    )
    assert cross_site.status == 403
    form = await dashboard.post("/api/people", data={"name": "Ada", "kind": "founder"})
    assert form.status == 415
    assert await db.fetchval("SELECT count(*) FROM contacts") == 0


async def test_mistakes_and_risky_retries_are_explained(dashboard, db):
    wrong = await dashboard.post("/api/people", json={"name": "Ada", "kind": "wizard", "org": "X"})
    assert wrong.status == 400 and "Unknown kind" in (await wrong.json())["error"]

    person = {"name": "Ada Lovelace", "kind": "founder", "org": "Engines"}
    await dashboard.post("/api/people", json=person)
    await db.execute("UPDATE contacts SET status = 'needs_attention'")
    await db.execute(
        "INSERT INTO deliveries SELECT id, organization_id, 'auto', 'unknown' FROM contacts"
    )
    ada = await db.fetchval("SELECT id FROM contacts")
    risky = await dashboard.post(f"/api/people/{ada}/retry", json={})
    assert risky.status == 409 and (await risky.json())["confirm"] == "not_sent"
    confirmed = await dashboard.post(f"/api/people/{ada}/retry", json={"not_sent": True})
    assert confirmed.status == 200
    assert await db.fetchval("SELECT status FROM contacts") == "found"


async def test_stop_works_while_gmail_is_still_being_checked(app, dashboard, site, monkeypatch):
    site.pages["/ada"] = BIO.format("Ada Lovelace")
    person = {"name": "Ada Lovelace", "kind": "professor", "url": site.url + "/ada", "org": "U"}
    await dashboard.post("/api/people", json=person)
    checking, checked = asyncio.Event(), asyncio.Event()

    async def slow_check():
        checking.set()
        await checked.wait()

    monkeypatch.setattr(app.mailer, "check", slow_check)
    await dashboard.post("/api/run", json={"mode": "draft"})
    await checking.wait()
    assert (await dashboard.post("/api/run/stop", json={})).status == 200
    checked.set()
    state = await finished(dashboard)
    assert state["run"]["claude_calls"] == 0 and not app.mailer.drafts
    assert [p["status"] for p in state["people"]] == ["found"]


async def test_sending_directly_stays_on_the_command_line(dashboard):
    response = await dashboard.post("/api/run", json={"mode": "auto"})
    assert response.status == 400 and "command line" in (await response.json())["error"]


def test_the_checks_say_which_one_failed():
    problems = ["These numbers aren't in any source: 2019."]
    states = {c["key"]: c["state"] for c in summarize_checks(problems, 150)}
    assert states["numbers"] == "failed" and states["claims"] == "passed"
    assert states["review"] == "skipped"
    review = summarize_checks(["Unsupported: she never said that"], 150)
    assert [c["key"] for c in review if c["state"] == "failed"] == ["review"]


async def test_the_sample_run_moves_people_along_and_can_be_stopped(db):
    await fill(db)
    statuses = "SELECT full_name, status FROM contacts WHERE full_name = ANY($1)"
    names = ["Leo Martins", "Ana Sousa", "Daniel Cho"]
    stopped = DemoRun(db, step_s=0.2)
    stopped.start("draft")
    stopped.stop()
    await asyncio.wait_for(stopped._task, 5)
    assert dict(await db.fetch(statuses, names))["Ana Sousa"] == "researched"

    run = DemoRun(db, step_s=0)
    run.start("draft")
    await asyncio.wait_for(run._task, 5)
    assert run.describe()["error"] is None and run.describe()["sample"]
    assert dict(await db.fetch(statuses, names)) == {
        "Leo Martins": "not_a_fit", "Ana Sousa": "in_drafts", "Daniel Cho": "in_drafts",
    }  # fmt: skip
    again = DemoRun(db, step_s=0)
    again.start("preview")
    await asyncio.wait_for(again._task, 5)
    assert dict(await db.fetch(statuses, names))["Ana Sousa"] == "ready"
    assert await db.fetchval("SELECT count(*) FROM jobs WHERE status = 'running'") == 0


async def test_sample_emails_pass_the_same_checks_as_real_ones(db):
    await fill(db)
    await fill(db)
    assert await db.fetchval("SELECT count(*) FROM contacts") == 9
    run = DemoRun(db, step_s=0)
    run.start("draft")
    await asyncio.wait_for(run._task, 5)
    profile = load_profile(Path("profile.example.yaml"))
    books, me = load_playbooks(Path("playbooks")), profile.sources()
    links = URL.findall("\n".join([*me.values(), profile.sign_off]))
    rows = await db.fetch(
        """
        SELECT c.full_name, c.kind, c.title, o.name AS org, m.*, e.content
        FROM messages m
        JOIN evidence e USING (contact_id)
        JOIN contacts c ON c.id = m.contact_id
        JOIN organizations o ON o.id = c.organization_id
        """
    )
    assert len(rows) == 7
    for row in rows:
        goal = profile.goals_for(row["kind"], row["goal_id"])[0]
        rules = Rules(
            recipient=row["full_name"],
            max_words=books[row["kind"]].max_words,
            sources={**me, "THEM:1": row["content"]},
            allowed_numbers_in=f"{goal.want} {goal.ask} {row['title']} {row['org']}",
            allowed_links=frozenset(u.rstrip(".,;:!?/") for u in links),
            never_say=tuple(profile.never_say),
        )
        claims = [Claim(**claim) for claim in json.loads(row["claims"])]
        draft = Draft(subject=row["subject"], body=row["body"], claims=claims)
        assert check_draft(draft, rules) == json.loads(row["problems"]), row["full_name"]

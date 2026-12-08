"""The dashboard: what it shows, what it lets you do, and whom it refuses."""

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from src.checks import URL, Claim, Draft, Rules, check_draft
from src.profile import load_playbooks, load_profile
from src.web.demo import fill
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
    assert detail["pages"]["THEM:1"] == site.url + "/ada"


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


async def test_sending_directly_stays_on_the_command_line(dashboard):
    response = await dashboard.post("/api/run", json={"mode": "auto"})
    assert response.status == 400 and "command line" in (await response.json())["error"]


async def test_sample_emails_pass_the_same_checks_as_real_ones(db):
    await fill(db)
    await fill(db)
    assert await db.fetchval("SELECT count(*) FROM contacts") == 9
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
    assert len(rows) == 5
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

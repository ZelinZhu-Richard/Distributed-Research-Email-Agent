"""The whole thing, end to end, including a regression test for each V1 bug."""

import asyncio
import os
import signal
import sys
from uuid import UUID

import pytest

from src.checks import Draft
from src.contacts import save_contact, save_org
from src.errors import FatalError, MaybeSentError, NotSentError, RejectedError, RetryableError
from src.stages.compose import Review
from src.stages.deliver import select_people
from src.stages.research import Fit
from src.stages.scan import People
from src.worker import Worker
from tests.conftest import TEST_DB, good_draft, person

BIO = "<p>{} studies uncertainty in forecasts. " + "More about the research group. " * 10 + "</p>"
NAMES = ("Ada Lovelace", "Bob Noyce", "Cy Young")


def directory(site, kind="Professor"):
    """A faculty page with three people, each with a profile page and an email."""
    rows = ""
    for name in NAMES:
        slug = name.split()[0].lower()
        rows += f"<li><a href='/{slug}'>{name}</a> {kind}, {slug}@u.edu</li>"
        site.pages[f"/{slug}"] = BIO.format(name)
    site.pages["/people"] = f"<h1>Our people</h1><ul>{rows}</ul>" + "<p>About us.</p>" * 20
    return People(
        people=[
            person(
                n,
                email=f"{n.split()[0].lower()}@u.edu",
                profile_url=f"{site.url}/{n.split()[0].lower()}",
            )
            for n in NAMES
        ]
    )


async def scan(app, site, kind="professor"):
    org = await save_org(app.db, name="U", url=site.url)
    source = await app.db.fetchval(
        "INSERT INTO sources (organization_id, url, kind) VALUES ($1, $2, $3) RETURNING id",
        org, site.url + "/people", kind,
    )  # fmt: skip
    await app.queue.enqueue("scan", source)


async def ready(app, name="Ada Lovelace", org="Org", email="ada@u.edu", **extra) -> UUID:
    """Someone with a finished email, waiting to be delivered."""
    org_id = await save_org(app.db, name=org, url=None)
    values = {"email_trust": "matched", "fit_score": 9, "status": "ready", **extra}
    contact_id = await save_contact(
        app.db, org_id=org_id, kind="professor", name=name, email=email, **values
    )
    await app.db.execute(
        "INSERT INTO messages VALUES ($1, 'g', 'ask', 'angle', 'Subject', 'Body', '[]', '[]')",
        contact_id,
    )
    await app.queue.enqueue("deliver", contact_id)
    return contact_id


async def run(app, mode="draft"):
    await Worker(app, mode).run()


async def statuses(app):
    return {r["full_name"]: r["status"] for r in await app.db.fetch("SELECT * FROM contacts")}


# ── The happy path ──────────────────────────────────────────────────────────


async def test_directory_becomes_one_gmail_draft_per_real_person(app, site):
    """V1 bug: a whole directory became a single 'professor' named PENDING_PARSE."""
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    await run(app)
    assert await statuses(app) == dict.fromkeys(NAMES, "in_drafts")
    assert {str(m["To"].addresses[0].addr_spec) for m in app.mailer.drafts} == {
        "ada@u.edu", "bob@u.edu", "cy@u.edu",
    }  # fmt: skip
    assert not app.mailer.sent


async def test_the_ask_depends_on_who_it_is(app, site):
    for name, kind in (("Ada Lovelace", "professor"), ("Bob Noyce", "founder")):
        site.pages["/" + kind] = BIO.format(name)
        org = await save_org(app.db, name=kind, url=None)
        contact = await save_contact(
            app.db, org_id=org, kind=kind, name=name, profile_url=f"{site.url}/{kind}"
        )
        await app.queue.enqueue("research", contact)
    await run(app)
    rows = await app.db.fetch(
        "SELECT kind, m.goal_id FROM contacts c JOIN messages m ON m.contact_id = c.id"
    )
    assert {r["kind"]: r["goal_id"] for r in rows} == {
        "professor": "summer-research", "founder": "internship",
    }  # fmt: skip
    for name, system, prompt in app.llm.log:
        if name == "Draft" and "Bob Noyce" in prompt:
            assert "founder" in system and "summer" not in system + prompt


async def test_auto_mode_sends(app, site):
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    await run(app, "auto")
    assert await statuses(app) == dict.fromkeys(NAMES, "sent")
    assert len(app.mailer.sent) == 3 and not app.mailer.drafts


async def test_preview_delivers_nothing(app, site):
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    await run(app, "preview")
    assert await statuses(app) == dict.fromkeys(NAMES, "ready")
    assert not app.mailer.drafts and not app.mailer.sent
    await run(app, "draft")
    assert len(app.mailer.drafts) == 3


async def test_running_again_never_contacts_anyone_twice(app, site):
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    for mode in ("draft", "auto", "auto"):
        await scan_again(app, site)
        await run(app, mode)
    assert len(app.mailer.drafts) == 3 and not app.mailer.sent


async def scan_again(app, site):
    if await app.db.fetchval("SELECT count(*) FROM sources"):
        source = await app.db.fetchval("SELECT id FROM sources")
        await app.queue.enqueue("scan", source, again=True)
    else:
        await scan(app, site)


async def test_several_workers_do_the_work_once(app, site):
    """V1 bug: two workers made 38 model calls for 20 calls of work."""
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    await asyncio.gather(*(run(app) for _ in range(3)))
    await run(app)
    assert len(app.mailer.drafts) == 3
    assert {n: app.llm.count(n) for n in ("People", "Fit", "Draft")} == {
        "People": 1, "Fit": 3, "Draft": 3,
    }  # fmt: skip


# ── Not trusting the model ──────────────────────────────────────────────────


async def test_invented_people_emails_and_links_are_discarded(app, site):
    directory(site)
    app.llm.on[People] = lambda prompt: People(
        people=[
            person("Ada Lovelace", email="ada.guess@u.edu", profile_url="http://evil.example/x"),
            person("Bob Noyce", email="ada@u.edu"),
            person("Cy Young", email="ada@u.edu"),
            person("Nobody Real", email="cy@u.edu"),
        ]
    )
    await scan(app, site)
    await run(app, "preview")
    rows = await app.db.fetch("SELECT full_name, email, profile_url FROM contacts")
    assert {tuple(r) for r in rows} == {(n, None, None) for n in NAMES}


async def test_email_is_found_on_the_profile_page(app, site):
    site.pages["/ada"] = BIO.format("Ada Lovelace") + "lovelace@u.edu or assistant@u.edu"
    org = await save_org(app.db, name="U", url=None)
    c = await save_contact(
        app.db, org_id=org, kind="professor", name="Ada Lovelace", profile_url=site.url + "/ada"
    )
    await app.queue.enqueue("research", c)
    await run(app, "preview")
    assert await app.db.fetchval("SELECT email FROM contacts") == "lovelace@u.edu"


async def prepare_one(app, site):
    site.pages["/ada"] = BIO.format("Ada Lovelace")
    org = await save_org(app.db, name="U", url=None)
    c = await save_contact(
        app.db, org_id=org, kind="professor", name="Ada Lovelace", email="ada@u.edu",
        email_trust="matched", profile_url=site.url + "/ada",
    )  # fmt: skip
    await app.queue.enqueue("research", c)


async def test_a_false_claim_is_rewritten(app, site):
    await prepare_one(app, site)
    answers = iter([["Claims a PhD; no source says so"], []])
    app.llm.on[Review] = lambda prompt: Review(unsupported=next(answers))
    await run(app, "auto")
    assert len(app.mailer.sent) == 1
    assert "Claims a PhD" in app.llm.prompts("Draft")[1]


async def test_invented_background_never_leaves_the_building(app, site):
    """V1 bug: the writer was told to describe your skills but given none."""
    await prepare_one(app, site)

    def boastful(prompt):
        draft = good_draft(prompt)
        return Draft(
            subject=draft.subject, claims=draft.claims, body=draft.body + " I won 12 awards."
        )

    app.llm.on[Draft] = boastful
    await run(app, "auto")
    assert await statuses(app) == {"Ada Lovelace": "needs_attention"}
    assert not app.mailer.sent and not app.mailer.drafts
    assert app.llm.count("Draft") == 3


async def test_poor_fit_is_not_written_to(app, site):
    await prepare_one(app, site)
    app.llm.on[Fit] = lambda prompt: Fit(reason="No link.", score=3)
    await run(app)
    assert await statuses(app) == {"Ada Lovelace": "not_a_fit"}
    assert app.llm.count("Draft") == 0


async def test_an_unreachable_homepage_does_not_sink_a_founder_with_a_good_page(app, site):
    site.pages["/ada"] = BIO.format("Ada Lovelace")
    org = await save_org(app.db, name="Engines", url="https://127.0.0.1")
    c = await save_contact(
        app.db, org_id=org, kind="founder", name="Ada Lovelace", profile_url=site.url + "/ada"
    )
    await app.queue.enqueue("research", c)
    await run(app)
    assert await statuses(app) == {"Ada Lovelace": "in_drafts"}


# ── Failure handling ────────────────────────────────────────────────────────


async def test_bad_answers_are_retried_a_limited_number_of_times(app, site):
    """V1 bug: one malformed answer was retried forever, with no delay."""
    await prepare_one(app, site)
    app.llm.on[Fit] = lambda prompt: RetryableError("malformed")
    await run(app)
    assert app.llm.calls == app.settings.max_attempts
    assert await statuses(app) == {"Ada Lovelace": "needs_attention"}


async def test_unexpected_crashes_are_limited_too(app, site):
    await prepare_one(app, site)
    app.llm.on[Fit] = lambda prompt: ZeroDivisionError()
    await run(app)
    assert app.llm.calls == app.settings.max_attempts


async def test_a_bad_key_loses_nothing(app, site):
    """V1 bug: one run with a bad API key marked everyone as done."""
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    working, app.llm.on[Fit] = app.llm.on[Fit], lambda prompt: FatalError("bad key")
    with pytest.raises(FatalError):
        await run(app)
    app.llm.on[Fit] = working
    await run(app)
    assert await statuses(app) == dict.fromkeys(NAMES, "in_drafts")


async def test_running_out_of_budget_resumes_where_it_stopped(app, site):
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    await scan(app, site)
    app.llm.limit = 6
    with pytest.raises(FatalError):
        await run(app)
    app.llm.limit = 1000
    await run(app)
    assert len(app.mailer.drafts) == 3


async def test_a_handoff_lost_in_a_crash_is_repaired(app, site):
    await prepare_one(app, site)
    await run(app, "preview")
    await app.db.execute("DELETE FROM jobs")
    await run(app)
    assert len(app.mailer.drafts) == 1


async def test_javascript_only_pages_say_so(app, site):
    site.pages["/people"] = "<div id=root></div>"
    await scan(app, site)
    await run(app)
    assert "JavaScript" in await app.db.fetchval("SELECT error FROM sources")


async def test_ctrl_c_exits_promptly(db, tmp_path):
    """V1 bug: Ctrl-C hung forever. Here a job is waiting for a retry 60 seconds away."""
    await db.execute(
        """
        INSERT INTO jobs (kind, target_id, priority, run_after)
        VALUES ('scan', gen_random_uuid(), 1, now() + interval '60 seconds')
        """
    )
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "src.main", "run", "--mode", "preview",
        env={
            **os.environ,
            "RA_DB_NAME": TEST_DB,
            "RA_ANTHROPIC_API_KEY": "x",
            "RA_PROFILE_PATH": "profile.example.yaml",
            "PYTHONUNBUFFERED": "1",
        },
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )  # fmt: skip
    assert b"Running" in await asyncio.wait_for(process.stdout.readline(), 15)
    await asyncio.sleep(0.5)
    process.send_signal(signal.SIGINT)
    await asyncio.wait_for(process.communicate(), 5)
    assert process.returncode == 0


# ── Delivery ────────────────────────────────────────────────────────────────


async def test_one_bad_address_does_not_block_the_rest(app):
    """V1 bug: the first failed send crashed the sender, forever."""
    for name in ("ada", "bob", "cy"):
        await ready(app, name=f"{name} Person", email=f"{name}@u.edu")
    app.mailer.fail = lambda m: RejectedError("no such user") if "ada@" in m["To"] else None
    await run(app, "auto")
    assert await statuses(app) == {
        "ada Person": "bounced", "bob Person": "sent", "cy Person": "sent",
    }  # fmt: skip


async def test_temporary_failure_is_retried(app):
    await ready(app)
    errors = iter([NotSentError("busy")])
    app.mailer.fail = lambda m: next(errors, None)
    await run(app, "auto")
    assert len(app.mailer.sent) == 1


async def test_wrong_password_mid_send_is_not_mistaken_for_maybe_sent(app):
    await ready(app)
    app.mailer.fail = lambda m: FatalError("bad password")
    with pytest.raises(FatalError):
        await run(app, "auto")
    app.mailer.fail = lambda m: None
    await run(app, "auto")
    assert len(app.mailer.sent) == 1


async def test_a_dropped_connection_is_never_resent(app):
    await ready(app)
    app.mailer.fail = lambda m: MaybeSentError("dropped")
    await run(app, "auto")
    app.mailer.fail = lambda m: None
    await run(app, "auto")
    assert await statuses(app) == {"Ada Lovelace": "needs_attention"}
    assert not app.mailer.sent


@pytest.mark.parametrize("mode", ["auto", "draft"])
async def test_a_crash_mid_send_is_never_resent(app, mode):
    contact = await ready(app)
    await app.db.execute(
        "INSERT INTO deliveries SELECT id, organization_id, 'auto', 'started' FROM contacts"
    )
    await run(app, mode)
    assert await statuses(app) == {"Ada Lovelace": "needs_attention"}, contact
    assert not app.mailer.sent and not app.mailer.drafts


@pytest.mark.parametrize(
    "extra, sent",
    [
        ({}, True),
        ({"email_trust": "unmatched"}, False),
        ({"email": None, "email_trust": None}, False),
        ({"fit_score": 7}, False),
        ({"fit_score": 3, "added_by_hand": True}, True),
    ],
)
async def test_auto_mode_falls_back_to_a_draft_when_unsure(app, extra, sent):
    await ready(app, **extra)
    await run(app, "auto")
    assert (len(app.mailer.sent), len(app.mailer.drafts)) == ((1, 0) if sent else (0, 1))


async def test_auto_mode_never_sends_a_draft_that_failed_its_checks(app):
    await ready(app)
    await app.db.execute("""UPDATE messages SET problems = '["made something up"]'""")
    await run(app, "auto")
    assert not app.mailer.sent and len(app.mailer.drafts) == 1


async def test_limits_per_day_and_per_organization(app):
    app.settings.max_per_day, app.settings.max_per_org = 3, 2
    for i in range(4):
        await ready(app, name=f"Person {i}", email=f"p{i}@u.edu", org="Same place")
    for i in range(4, 8):
        await ready(app, name=f"Person {i}", email=f"p{i}@u.edu", org=f"Place {i}")
    await run(app, "auto")
    assert len(app.mailer.sent) == 3
    same = sum(m["To"].addresses[0].addr_spec in ("p0@u.edu", "p1@u.edu", "p2@u.edu", "p3@u.edu")
               for m in app.mailer.sent)  # fmt: skip
    assert same <= 2
    await app.db.execute("UPDATE jobs SET run_after = now() WHERE status = 'queued'")
    await run(app, "auto")
    assert len(app.mailer.sent) == 3


async def test_only_the_best_people_are_written_to(app, site):
    app.settings.max_per_org = 1
    found = directory(site)
    app.llm.on[People] = lambda prompt: found
    app.llm.on[Fit] = lambda p: Fit(reason="r", score=10 if "professor: Bob" in p else 8)
    await scan(app, site)
    await run(app)
    result = await statuses(app)
    assert result["Bob Noyce"] == "in_drafts"
    assert sorted(result.values()) == ["assessed", "assessed", "in_drafts"]
    assert app.llm.count("Draft") == 1


async def test_do_not_contact_list_is_respected(app):
    await ready(app, email="Ada@U.edu")
    await app.db.execute("INSERT INTO suppressions VALUES ('ada@u.edu')")
    await run(app, "auto")
    assert await statuses(app) == {"Ada Lovelace": "dropped"}
    assert not app.mailer.sent


async def test_dropping_someone_while_their_page_loads_sticks(app, site, monkeypatch):
    site.pages["/ada"] = BIO.format("Ada Lovelace") + "<p>ada@u.edu</p>"
    org = await save_org(app.db, name="U", url=site.url)
    ada = await save_contact(
        app.db,
        org_id=org,
        kind="professor",
        name="Ada Lovelace",
        profile_url=site.url + "/ada",
        added_by_hand=True,
    )
    await app.queue.enqueue("research", ada)
    fetch = app.web.fetch

    async def fetch_then_drop(url):
        page = await fetch(url)
        await app.db.execute("UPDATE contacts SET status = 'dropped' WHERE id = $1", ada)
        return page

    monkeypatch.setattr(app.web, "fetch", fetch_then_drop)
    await run(app, "auto")
    assert await statuses(app) == {"Ada Lovelace": "dropped"}
    assert not app.mailer.sent and not app.mailer.drafts


async def test_dropping_someone_while_people_are_chosen_sticks(app):
    ada = await ready(app, status="assessed")
    async with app.db.pool.acquire() as conn:
        dropping = conn.transaction()
        await dropping.start()
        await conn.execute("UPDATE contacts SET status = 'dropped' WHERE id = $1", ada)
        choosing = asyncio.create_task(select_people(app))
        await asyncio.sleep(0.3)  # it has read the list and is waiting for the row
        await dropping.commit()
    assert await choosing == 0
    assert await statuses(app) == {"Ada Lovelace": "dropped"}

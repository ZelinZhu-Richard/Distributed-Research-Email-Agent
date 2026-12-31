from pathlib import Path

import pytest

from src.errors import FatalError
from src.main import build_parser
from src.profile import Profile, load_playbooks, load_profile
from tests.conftest import PROFILE


@pytest.fixture
def cli(settings, db):
    settings.profile_path = Path("profile.example.yaml")

    async def call(*words):
        args = build_parser().parse_args(words)
        await args.func(settings, db, args)

    return call


def test_the_example_profile_and_playbooks_are_valid():
    profile, books = load_profile(Path("profile.example.yaml")), load_playbooks(Path("playbooks"))
    assert all(profile.goals_for(kind) for kind in books)


def test_profile_mistakes_are_explained(tmp_path):
    with pytest.raises(FatalError, match="Copy profile.example.yaml"):
        load_profile(tmp_path / "missing.yaml")
    with pytest.raises(ValueError, match="repeated fact id: tool"):
        Profile.model_validate({**PROFILE, "facts": [PROFILE["facts"][0]] * 2})


def test_private_files_are_git_ignored():
    ignored = Path(".gitignore").read_text().splitlines()
    assert {".env", "profile.yaml"} <= set(ignored)


async def test_add_show_status_drop(cli, db, capsys):
    await cli("add", "Ada Lovelace", "--kind", "founder", "--org", "Engines", "--email", "a@e.co")
    await cli("add", "ada lovelace", "--kind", "founder", "--org", "Engines")
    await cli("show", "lovelace")
    await cli("status")
    await cli("drop", "lovelace")
    out = capsys.readouterr().out
    assert "already in your list" in out and "Ada Lovelace, founder, Engines" in out
    assert await db.fetchval("SELECT email FROM suppressions") == "a@e.co"
    assert await db.fetchval("SELECT status FROM contacts") == "dropped"


async def test_people_added_by_social_link_belong_to_their_own_companies(cli, db):
    for name, org in (("Ada Lovelace", "Engines"), ("Bob Noyce", "Fairchild")):
        link = f"https://www.linkedin.com/in/{org}"
        await cli("add", name, "--kind", "founder", "--org", org, "--url", link)
    assert await db.fetchval("SELECT count(*) FROM organizations") == 2
    with pytest.raises(FatalError, match="which organization"):
        await cli("add", "Cy Young", "--kind", "founder", "--url", "https://x.com/cy")


async def test_import(cli, db, tmp_path):
    path = tmp_path / "people.csv"
    path.write_text("﻿Name,Kind,Org,Notes\nAda Lovelace,founder,Engines,Met in SF\n")
    await cli("import", str(path))
    row = await db.fetchrow("SELECT * FROM contacts")
    assert (row["full_name"], row["notes"], row["added_by_hand"]) == (
        "Ada Lovelace", "Met in SF", True,
    )  # fmt: skip


@pytest.mark.parametrize(
    "words, message",
    [
        (["--kind", "wizard", "--org", "X"], "Unknown kind"),
        (["--kind", "founder"], "URL or an organization"),
        (["--kind", "founder", "--org", "X", "--email", "nope"], "isn't an email"),
        (["--kind", "founder", "--org", "X", "--goal", "nope"], "no goal called"),
    ],
)
async def test_add_mistakes_are_explained(cli, words, message):
    with pytest.raises(FatalError, match=message):
        await cli("add", "Ada Lovelace", *words)


async def test_scan_queues_a_job(cli, db):
    await cli("scan", "https://cs.example.edu/people", "--kind", "professor")
    assert await db.fetchval("SELECT kind FROM jobs") == "scan"


@pytest.mark.parametrize("delivery", ["unknown", "started"])
async def test_retry_refuses_when_the_email_may_have_gone_out(cli, db, delivery):
    await cli("add", "Ada Lovelace", "--kind", "founder", "--org", "Engines")
    await db.execute("UPDATE contacts SET status = 'needs_attention'")
    await db.execute(
        "INSERT INTO deliveries SELECT id, organization_id, 'auto', $1 FROM contacts", delivery
    )
    with pytest.raises(FatalError, match="may already have"):
        await cli("retry", "Ada")
    await cli("retry", "Ada", "--not-sent")
    assert await db.fetchval("SELECT status FROM contacts") == "found"


async def test_an_interrupted_draft_can_be_retried_freely(cli, db):
    await cli("add", "Ada Lovelace", "--kind", "founder", "--org", "Engines")
    await db.execute("UPDATE contacts SET status = 'needs_attention'")
    await db.execute(
        "INSERT INTO deliveries SELECT id, organization_id, 'draft', 'started' FROM contacts"
    )
    await cli("retry", "Ada")
    assert await db.fetchval("SELECT status FROM contacts") == "found"

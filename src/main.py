"""Command line. Run `python -m src.main --help`."""

from __future__ import annotations

import argparse
import asyncio
import csv
import signal
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import asyncpg

from src.app import App
from src.config import Mode, Settings
from src.contacts import save_contact, save_org
from src.db.pool import Database
from src.errors import FatalError, RetryableError
from src.llm import Claude
from src.logging_config import setup_logging
from src.mailer import Gmail
from src.profile import load_playbooks, load_profile
from src.queue import JobQueue
from src.scraper.client import WebClient
from src.worker import Worker

_STATUS_LABELS = {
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


@asynccontextmanager
async def open_db(settings: Settings) -> AsyncIterator[Database]:
    try:
        db = await Database.connect(settings)
    except (OSError, asyncpg.PostgresError) as exc:
        raise FatalError(f"Can't reach Postgres ({exc}). Try: docker compose up -d") from exc
    try:
        await db.migrate()
        yield db
    finally:
        await db.close()


@asynccontextmanager
async def open_app(settings: Settings, db: Database) -> AsyncIterator[App]:
    profile, playbooks = load_profile(settings.profile_path), load_playbooks(settings.playbook_dir)
    llm, web = Claude(settings), WebClient(settings)
    await web.open()
    try:
        queue = JobQueue(db, settings.lease_s)
        yield App(settings, db, queue, profile, playbooks, llm, web, Gmail(settings))
    finally:
        await web.close()
        await llm.close()


def _check_kind(settings: Settings, kind: str) -> None:
    kinds = load_playbooks(settings.playbook_dir)
    if kind not in kinds:
        raise FatalError(f"Unknown kind {kind!r}. Choose from: {', '.join(kinds)}")


async def _find(db: Database, name: str) -> Any:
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


async def cmd_check(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    print("ok  Postgres")
    profile = load_profile(settings.profile_path)
    books = load_playbooks(settings.playbook_dir)
    print(f"ok  Profile: {profile.name}, {len(profile.facts)} facts, {len(profile.goals)} goals")
    for kind in books:
        goals = profile.goals_for(kind)
        print(f"{'ok ' if goals else '-- '} {kind}: {', '.join(g.id for g in goals) or 'no goals'}")
    unknown = {k for g in profile.goals for k in g.people} - set(books)
    if unknown:
        raise FatalError(f"These goals have no playbook: {', '.join(sorted(unknown))}")
    Claude(settings)
    print("ok  Claude key is set (not tested)")
    await Gmail(settings).check()
    print("ok  Gmail login")
    print(f"\nDelivery mode: {settings.delivery_mode}")


async def cmd_scan(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    _check_kind(settings, args.kind)
    org_id = await save_org(db, name=args.org, url=args.url)
    source_id = await db.fetchval(
        """
        INSERT INTO sources (organization_id, url, kind) VALUES ($1, $2, $3)
        ON CONFLICT (url) DO UPDATE SET kind = $3, error = NULL RETURNING id
        """,
        org_id, args.url, args.kind,
    )  # fmt: skip
    await JobQueue(db, settings.lease_s).enqueue("scan", source_id, again=True)
    print("Queued. Start it with: python -m src.main run")


async def _add(settings: Settings, db: Database, row: dict[str, str | None]) -> bool:
    kind, name = row.get("kind") or "", " ".join((row.get("name") or "").split())
    _check_kind(settings, kind)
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


async def cmd_add(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    added = await _add(settings, db, vars(args))
    print(f"Added {args.name}." if added else f"{args.name} is already in your list.")


async def cmd_import(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    with Path(args.file).open(newline="", encoding="utf-8-sig") as f:
        rows = [
            {k.strip().lower(): (v or "").strip() or None for k, v in r.items() if k}
            for r in csv.DictReader(f)
        ]
    added = 0
    for number, row in enumerate(rows, 2):
        try:
            added += await _add(settings, db, row)
        except FatalError as exc:
            raise FatalError(f"{args.file} line {number}: {exc}") from exc
    print(f"Added {added} of {len(rows)} (the rest were already in your list).")


async def cmd_run(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    mode: Mode = args.mode or settings.delivery_mode
    if mode != "preview":
        await Gmail(settings).check()
    async with open_app(settings, db) as app:
        worker = Worker(app, mode)
        loop = asyncio.get_running_loop()

        def on_signal() -> None:
            print("\nFinishing up. Press Ctrl-C again to stop now.", file=sys.stderr)
            worker.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, on_signal)
        print(f"Running in {mode} mode...")
        try:
            await worker.run()
        finally:
            print(f"\nClaude calls: {app.llm.calls}")
            await cmd_status(settings, db, args)


async def cmd_status(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    counts = {
        r["status"]: r["n"]
        for r in await db.fetch("SELECT status, count(*) AS n FROM contacts GROUP BY status")
    }
    if not counts:
        print("Nobody here yet. Use 'scan' or 'add'.")
    for status, label in _STATUS_LABELS.items():
        if status in counts:
            print(f"{counts[status]:5}  {label}")
    for r in await db.fetch(
        """
        SELECT full_name, status_reason FROM contacts
        WHERE status IN ('needs_attention', 'bounced') ORDER BY updated_at DESC LIMIT 10
        """
    ):
        print(f"\n  ! {r['full_name']}: {r['status_reason']}")
    for r in await db.fetch("SELECT url, error FROM sources WHERE error IS NOT NULL"):
        print(f"\n  ! {r['url']}: {r['error']}")


async def cmd_show(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await _find(db, args.name)
    print(f"{c['full_name']}, {c['title'] or c['kind']}, {c['org_name']}")
    print(f"Email:  {c['email'] or 'not found'}")
    print(f"Status: {_STATUS_LABELS[c['status']]}")
    if c["fit_score"]:
        print(f"Fit:    {c['fit_score']}/10. {c['fit_reason']}")
    if c["status_reason"] and c["status_reason"] != c["fit_reason"]:
        print(f"Note:   {c['status_reason']}")
    m = await db.fetchrow("SELECT * FROM messages WHERE contact_id = $1", c["id"])
    if m:
        print(f"Goal:   {m['goal_id']}\nAngle:  {m['angle']}\nAsk:    {m['ask']}")
        print(f"\nSubject: {m['subject']}\n\n{m['body']}")


async def cmd_retry(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await _find(db, args.name)
    if c["status"] not in ("needs_attention", "not_a_fit"):
        raise FatalError(f"{c['full_name']} is '{_STATUS_LABELS[c['status']]}'; nothing to retry")
    # 'started' in auto mode means sending was cut off, so the email may have gone out too.
    maybe_sent = await db.fetchval(
        """
        SELECT status = 'unknown' OR (status = 'started' AND route = 'auto')
        FROM deliveries WHERE contact_id = $1
        """,
        c["id"],
    )
    if maybe_sent and not args.not_sent:
        raise FatalError(
            f"{c['full_name']} may already have your email. If it isn't in your Sent folder, "
            "run this again with --not-sent."
        )
    await db.execute("DELETE FROM deliveries WHERE contact_id = $1", c["id"])
    await db.execute(
        """
        UPDATE contacts SET status = 'found', status_reason = NULL, added_by_hand = TRUE
        WHERE id = $1
        """,
        c["id"],
    )
    await JobQueue(db, settings.lease_s).enqueue("research", c["id"], again=True)
    print(f"{c['full_name']} will be retried on the next run.")


async def cmd_draft_anyway(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await _find(db, args.name)
    failed = await db.fetchval(
        "SELECT jsonb_array_length(problems) FROM messages WHERE contact_id = $1", c["id"]
    )
    if c["status"] != "needs_attention" or not failed:
        raise FatalError(f"{c['full_name']} doesn't have a draft that failed its checks")
    await db.execute("UPDATE contacts SET status = 'ready' WHERE id = $1", c["id"])
    await JobQueue(db, settings.lease_s).enqueue("deliver", c["id"], again=True)
    print("It will go to your Gmail drafts on the next run. Fix it there before sending.")


async def cmd_drop(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await _find(db, args.name)
    if c["email"]:
        await db.execute(
            "INSERT INTO suppressions (email) VALUES (lower($1)) ON CONFLICT DO NOTHING", c["email"]
        )
    await db.execute(
        "UPDATE contacts SET status = 'dropped', status_reason = 'You dropped them' WHERE id = $1",
        c["id"],
    )
    print(f"{c['full_name']} won't be contacted.")


async def cmd_eval(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    from evals.fit import evaluate

    async with open_app(settings, db) as app:
        await evaluate(app, Path(args.file))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src.main", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="check your setup").set_defaults(func=cmd_check)

    p = sub.add_parser("scan", help="find people on a faculty list or team page")
    p.add_argument("url")
    p.add_argument("--kind", required=True, help="professor, founder, or any playbook name")
    p.add_argument("--org", help="organization name")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("add", help="add one person")
    p.add_argument("name")
    p.add_argument("--kind", required=True)
    p.add_argument("--url", help="their profile or company page")
    p.add_argument("--org")
    p.add_argument("--email")
    p.add_argument("--title")
    p.add_argument("--notes", help="anything you know, e.g. 'met at AI Startup School'")
    p.add_argument("--goal", help="force one goal from profile.yaml")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("import", help="add people from a CSV with the same columns as 'add'")
    p.add_argument("file")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("run", help="research, write and deliver")
    p.add_argument("--mode", choices=["preview", "draft", "auto"])
    p.set_defaults(func=cmd_run)

    sub.add_parser("status", help="where everyone stands").set_defaults(func=cmd_status)
    for name, func, text in (
        ("show", cmd_show, "show one person and their email"),
        ("retry", cmd_retry, "start over on someone"),
        ("draft-anyway", cmd_draft_anyway, "send a draft that failed its checks to Gmail drafts"),
        ("drop", cmd_drop, "never contact someone"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("name")
        if name == "retry":
            p.add_argument("--not-sent", action="store_true")
        p.set_defaults(func=func)

    p = sub.add_parser("eval", help="measure the fit scorer against your own labels")
    p.add_argument("file")
    p.set_defaults(func=cmd_eval)
    return parser


async def _main(args: argparse.Namespace) -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    async with open_db(settings) as db:
        await args.func(settings, db, args)


def main() -> None:
    args = build_parser().parse_args()
    try:
        asyncio.run(_main(args))
    except (FatalError, RetryableError) as exc:
        sys.exit(f"Stopped: {exc}")


if __name__ == "__main__":
    main()

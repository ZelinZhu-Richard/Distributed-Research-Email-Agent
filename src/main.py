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

import asyncpg

from src.actions import (
    STATUS_LABELS,
    MaybeAlreadySentError,
    add_person,
    draft_anyway,
    drop_person,
    find_person,
    queue_scan,
    retry_person,
)
from src.app import App
from src.config import Mode, Settings
from src.db.pool import Database
from src.errors import FatalError, RetryableError
from src.llm import Claude
from src.logging_config import setup_logging
from src.mailer import Gmail
from src.profile import load_playbooks, load_profile
from src.queue import JobQueue
from src.scraper.client import WebClient
from src.worker import Worker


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
    await queue_scan(settings, db, args.url, args.kind, args.org)
    print("Queued. Start it with: python -m src.main run")


async def cmd_add(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    added = await add_person(settings, db, vars(args))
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
            added += await add_person(settings, db, row)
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
    for status, label in STATUS_LABELS.items():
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
    c = await find_person(db, args.name)
    print(f"{c['full_name']}, {c['title'] or c['kind']}, {c['org_name']}")
    print(f"Email:  {c['email'] or 'not found'}")
    print(f"Status: {STATUS_LABELS[c['status']]}")
    if c["fit_score"]:
        print(f"Fit:    {c['fit_score']}/10. {c['fit_reason']}")
    if c["status_reason"] and c["status_reason"] != c["fit_reason"]:
        print(f"Note:   {c['status_reason']}")
    m = await db.fetchrow("SELECT * FROM messages WHERE contact_id = $1", c["id"])
    if m:
        print(f"Goal:   {m['goal_id']}\nAngle:  {m['angle']}\nAsk:    {m['ask']}")
        print(f"\nSubject: {m['subject']}\n\n{m['body']}")


async def cmd_retry(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await find_person(db, args.name)
    try:
        await retry_person(settings, db, c, not_sent=args.not_sent)
    except MaybeAlreadySentError as exc:
        raise FatalError(
            f"{exc} If it isn't in your Sent folder, run this again with --not-sent."
        ) from None
    print(f"{c['full_name']} will be retried on the next run.")


async def cmd_draft_anyway(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    await draft_anyway(settings, db, await find_person(db, args.name))
    print("It will go to your Gmail drafts on the next run. Fix it there before sending.")


async def cmd_drop(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    c = await find_person(db, args.name)
    await drop_person(db, c)
    print(f"{c['full_name']} won't be contacted.")


async def cmd_eval(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    from evals.fit import evaluate

    async with open_app(settings, db) as app:
        await evaluate(app, Path(args.file))


async def cmd_ui(settings: Settings, db: Database, args: argparse.Namespace) -> None:
    from src.web.server import serve

    if args.demo:
        from src.web.demo import fill

        await fill(db)
    await serve(settings, db, open_app, port=args.port, browser=not args.no_browser, demo=args.demo)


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

    p = sub.add_parser("ui", help="open the dashboard in your browser")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    p.add_argument("--demo", action="store_true", help="show sample people in a separate database")
    p.set_defaults(func=cmd_ui)

    p = sub.add_parser("eval", help="measure the fit scorer against your own labels")
    p.add_argument("file")
    p.set_defaults(func=cmd_eval)
    return parser


async def _main(args: argparse.Namespace) -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    if getattr(args, "demo", False):
        from src.web.demo import use_demo_database

        await use_demo_database(settings)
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

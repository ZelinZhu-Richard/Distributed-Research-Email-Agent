"""The dashboard: a page on your own machine for your list, your emails and your runs."""

from __future__ import annotations

import asyncio
import json
import logging
import signal
import webbrowser
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from aiohttp import web

from src.actions import (
    STATUS_LABELS,
    MaybeAlreadySentError,
    add_person,
    draft_anyway,
    drop_person,
    queue_scan,
    retry_person,
)
from src.app import App
from src.checks import summarize_checks
from src.config import Mode, Settings
from src.contacts import load_contact
from src.db.pool import Database
from src.errors import FatalError, RetryableError
from src.profile import load_playbooks, load_profile
from src.web.demo import DemoRun
from src.worker import Worker

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
OpenApp = Callable[[Settings, Database], AbstractAsyncContextManager[App]]
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]

_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(when: datetime | None) -> str | None:
    return when.isoformat() if when else None


class Run:
    """At most one run at a time, in the background, so the page stays responsive."""

    def __init__(self, settings: Settings, db: Database, open_app: OpenApp) -> None:
        self._s, self._db, self._open_app = settings, db, open_app
        self.mode: Mode | None = None
        self.error: str | None = None
        self.started_at: datetime | None = None
        self.finished_at: datetime | None = None
        self._app: App | None = None
        self._worker: Worker | None = None
        self._task: asyncio.Task[None] | None = None
        self._stopping = False

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self, mode: Mode) -> None:
        if self.running:
            raise FatalError("A run is already going.")
        self.mode, self.error, self._app, self._stopping = mode, None, None, False
        self.started_at, self.finished_at = _now(), None
        self._task = asyncio.create_task(self._go(mode))

    async def _go(self, mode: Mode) -> None:
        try:
            async with self._open_app(self._s, self._db) as app:
                self._app = app
                if mode != "preview":
                    await app.mailer.check()
                if self._stopping:  # Stop was clicked before there was a worker to stop.
                    return
                self._worker = Worker(app, mode)
                await self._worker.run()
        except (FatalError, RetryableError) as exc:
            self.error = str(exc)
        except Exception as exc:
            logger.exception("run failed")
            self.error = f"The run stopped: {type(exc).__name__}: {exc}"
        finally:
            self._worker = None
            self.finished_at = _now()

    def stop(self) -> None:
        """First call: finish what's in progress. Second call: drop it."""
        self._stopping = True
        if self._worker is not None:
            self._worker.stop()

    async def close(self) -> None:
        if self._task is not None and self.running:
            self.stop()
            self.stop()
            await asyncio.gather(self._task, return_exceptions=True)

    def describe(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "stopping": self._stopping and self.running,
            "mode": self.mode,
            "error": self.error,
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "claude_calls": self._app.llm.calls if self._app else 0,
            "sample": False,
        }


class Runner(Protocol):
    """A run the dashboard can start and watch: a real one, or the sample run in --demo."""

    @property
    def running(self) -> bool: ...

    def start(self, mode: Mode) -> None: ...

    def stop(self) -> None: ...

    async def close(self) -> None: ...

    def describe(self) -> dict[str, Any]: ...


SETTINGS = web.AppKey("settings", Settings)
DB = web.AppKey("db", Database)
RUN = web.AppKey("run", Runner)
DEMO = web.AppKey("demo", bool)


def _local_hosts(request: web.Request) -> set[str]:
    sockname = request.transport.get_extra_info("sockname") if request.transport else None
    port = sockname[1] if sockname else 0
    return {f"127.0.0.1:{port}", f"localhost:{port}"}


@web.middleware
async def guard(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Only this machine's browser may use the dashboard, and only this page may change things.

    Checking Host stops other websites from reaching it through DNS rebinding. Requiring JSON
    and a matching Origin stops them from posting forms to it.
    """
    hosts = _local_hosts(request)
    if request.host not in hosts:
        return web.Response(status=403, text="Open the dashboard at http://127.0.0.1")
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("Origin")
        if origin is not None and origin not in {f"http://{h}" for h in hosts}:
            return web.json_response({"error": "Requests must come from the dashboard"}, status=403)
        if request.content_type != "application/json":
            return web.json_response({"error": "Send JSON"}, status=415)
    try:
        response = await handler(request)
    except MaybeAlreadySentError as exc:
        response = web.json_response({"error": str(exc), "confirm": "not_sent"}, status=409)
    except FatalError as exc:
        response = web.json_response({"error": str(exc)}, status=400)
    response.headers.update(_HEADERS)
    return response


async def _body(request: web.Request) -> dict[str, str | None]:
    try:
        data = await request.json()
    except json.JSONDecodeError:
        raise FatalError("That request wasn't valid JSON") from None
    if not isinstance(data, dict):
        raise FatalError("That request wasn't a JSON object")
    return {k: (str(v).strip() or None) if v is not None else None for k, v in data.items()}


async def _contact(request: web.Request) -> Any:
    try:
        contact_id = UUID(request.match_info["id"])
    except ValueError:
        raise web.HTTPNotFound() from None
    c = await load_contact(request.app[DB], contact_id)
    if c is None:
        raise web.HTTPNotFound()
    return c


def _setup(s: Settings) -> tuple[dict[str, Any], dict[str, list[dict[str, str]]]]:
    """What's missing before a run can work, and the kinds and goals the forms offer."""
    profile_error, name, sign_off, kinds = None, None, None, {}
    try:
        profile = load_profile(s.profile_path)
        name, sign_off = profile.name, profile.sign_off.strip()
        kinds = {
            kind: [{"id": g.id, "want": g.want} for g in profile.goals_for(kind)]
            for kind in load_playbooks(s.playbook_dir)
        }
    except FatalError as exc:
        profile_error = str(exc).splitlines()[0]
    setup = {
        "profile_name": name,
        "sign_off": sign_off,
        "profile_error": profile_error,
        "claude": bool(s.anthropic_api_key.get_secret_value()),
        "gmail": bool(s.gmail_address and s.gmail_app_password.get_secret_value()),
    }
    return setup, kinds


async def index(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC / "index.html")


async def state(request: web.Request) -> web.Response:
    s, db = request.app[SETTINGS], request.app[DB]
    setup, kinds = _setup(s)
    people = await db.fetch(
        """
        SELECT c.id, c.full_name, c.kind, c.title, c.status, c.fit_score, c.updated_at,
               o.name AS org_name, m.contact_id IS NOT NULL AS has_email
        FROM contacts c
        JOIN organizations o ON o.id = c.organization_id
        LEFT JOIN messages m ON m.contact_id = c.id
        ORDER BY c.updated_at DESC, c.full_name
        """
    )
    working = await db.fetch(
        """
        SELECT j.kind, coalesce(c.full_name, s.url) AS target
        FROM jobs j
        LEFT JOIN contacts c ON c.id = j.target_id
        LEFT JOIN sources s ON s.id = j.target_id
        WHERE j.status = 'running' ORDER BY j.created_at LIMIT 4
        """
    )
    waiting = await db.fetchval("SELECT count(*) FROM jobs WHERE status = 'queued'")
    page_errors = await db.fetch("SELECT url, error FROM sources WHERE error IS NOT NULL")
    return web.json_response(
        {
            "demo": request.app[DEMO],
            "setup": setup,
            "kinds": kinds,
            "labels": STATUS_LABELS,
            "limits": {
                "per_day": s.max_per_day,
                "per_org": s.max_per_org,
                "org_window_days": s.org_window_days,
                "min_fit": s.min_fit,
            },
            "people": [
                {
                    "id": str(p["id"]),
                    "name": p["full_name"],
                    "kind": p["kind"],
                    "title": p["title"],
                    "org": p["org_name"],
                    "status": p["status"],
                    "fit": p["fit_score"],
                    "has_email": p["has_email"],
                }
                for p in people
            ],
            "working": [{"kind": w["kind"], "target": w["target"]} for w in working],
            "waiting": waiting,
            "page_errors": [{"url": e["url"], "error": e["error"]} for e in page_errors],
            "run": request.app[RUN].describe(),
        }
    )


def _profile_sources(s: Settings) -> dict[str, dict[str, str | None]]:
    try:
        mine = load_profile(s.profile_path).sources()
    except FatalError:
        return {}
    return {key: {"label": "Your profile", "url": None, "text": text} for key, text in mine.items()}


def _max_words(s: Settings, kind: str) -> int:
    try:
        return load_playbooks(s.playbook_dir)[kind].max_words
    except (FatalError, KeyError):
        return 150


async def person(request: web.Request) -> web.Response:
    s, db = request.app[SETTINGS], request.app[DB]
    c = await _contact(request)
    m = await db.fetchrow("SELECT * FROM messages WHERE contact_id = $1", c["id"])
    pages = await db.fetch(
        "SELECT source_id, url, content FROM evidence WHERE contact_id = $1 ORDER BY source_id",
        c["id"],
    )
    sources: dict[str, dict[str, str | None]] = _profile_sources(s)
    for page in pages:
        sources[page["source_id"]] = {
            "label": "Their page",
            "url": page["url"],
            "text": page["content"],
        }
    if c["notes"]:
        sources["NOTES"] = {"label": "Your notes", "url": None, "text": c["notes"]}
    delivery = await db.fetchrow(
        "SELECT route, status, started_at FROM deliveries WHERE contact_id = $1", c["id"]
    )
    message = None
    if m is not None:
        problems = json.loads(m["problems"])
        message = {
            "goal": m["goal_id"],
            "ask": m["ask"],
            "angle": m["angle"],
            "subject": m["subject"],
            "body": m["body"],
            "claims": json.loads(m["claims"]),
            "problems": problems,
            "checks": summarize_checks(problems, _max_words(s, c["kind"])),
            "written_at": _iso(m["written_at"]),
        }
    return web.json_response(
        {
            "id": str(c["id"]),
            "name": c["full_name"],
            "kind": c["kind"],
            "title": c["title"],
            "org": c["org_name"],
            "email": c["email"],
            "email_trust": c["email_trust"],
            "url": c["profile_url"],
            "notes": c["notes"],
            "status": c["status"],
            "status_reason": c["status_reason"],
            "fit": c["fit_score"],
            "fit_reason": c["fit_reason"],
            "added_by_hand": c["added_by_hand"],
            "sources": sources,
            "message": message,
            "delivery": dict(delivery, started_at=_iso(delivery["started_at"]))
            if delivery
            else None,
        }
    )


async def add(request: web.Request) -> web.Response:
    row = await _body(request)
    added = await add_person(request.app[SETTINGS], request.app[DB], row)
    return web.json_response({"added": added})


async def scan(request: web.Request) -> web.Response:
    row = await _body(request)
    url, kind = row.get("url") or "", row.get("kind") or ""
    if not url.startswith(("http://", "https://")):
        raise FatalError("Give the page's full address, starting with https://")
    await queue_scan(request.app[SETTINGS], request.app[DB], url, kind, row.get("org"))
    return web.json_response({"queued": True})


async def retry(request: web.Request) -> web.Response:
    row = await _body(request)
    c = await _contact(request)
    not_sent = row.get("not_sent") in ("true", "True", "1")
    await retry_person(request.app[SETTINGS], request.app[DB], c, not_sent=not_sent)
    return web.json_response({"ok": True})


async def anyway(request: web.Request) -> web.Response:
    await draft_anyway(request.app[SETTINGS], request.app[DB], await _contact(request))
    return web.json_response({"ok": True})


async def drop(request: web.Request) -> web.Response:
    await drop_person(request.app[DB], await _contact(request))
    return web.json_response({"ok": True})


async def start_run(request: web.Request) -> web.Response:
    mode = (await _body(request)).get("mode")
    modes: dict[str | None, Mode] = {"preview": "preview", "draft": "draft"}
    if mode not in modes:
        raise FatalError("Choose preview or draft. Sending directly stays on the command line.")
    request.app[RUN].start(modes[mode])
    return web.json_response(request.app[RUN].describe())


async def stop_run(request: web.Request) -> web.Response:
    request.app[RUN].stop()
    return web.json_response(request.app[RUN].describe())


def make_app(
    settings: Settings, db: Database, run: Runner, *, demo: bool = False
) -> web.Application:
    app = web.Application(middlewares=[guard])
    app[SETTINGS], app[DB], app[RUN], app[DEMO] = settings, db, run, demo
    app.router.add_get("/", index)
    app.router.add_static("/static/", STATIC)
    app.router.add_get("/api/state", state)
    app.router.add_get("/api/people/{id}", person)
    app.router.add_post("/api/people", add)
    app.router.add_post("/api/people/{id}/retry", retry)
    app.router.add_post("/api/people/{id}/draft-anyway", anyway)
    app.router.add_post("/api/people/{id}/drop", drop)
    app.router.add_post("/api/scan", scan)
    app.router.add_post("/api/run", start_run)
    app.router.add_post("/api/run/stop", stop_run)
    return app


async def serve(
    settings: Settings, db: Database, open_app: OpenApp, *, port: int, browser: bool, demo: bool
) -> None:
    run: Runner = DemoRun(db) if demo else Run(settings, db, open_app)
    runner = web.AppRunner(make_app(settings, db, run, demo=demo), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", port).start()
    except OSError:
        await runner.cleanup()
        raise FatalError(
            f"Port {port} is busy. Try: python -m src.main ui --port {port + 1}"
        ) from None
    url = f"http://127.0.0.1:{port}/"
    print(f"Dashboard{' (sample data)' if demo else ''}: {url}\nPress Ctrl-C to stop.")
    if browser:
        webbrowser.open(url)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    try:
        await stop.wait()
    finally:
        print("\nStopping.")
        await run.close()
        await runner.cleanup()

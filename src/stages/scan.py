"""Read a directory page (faculty list, team page) and save the people on it."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from uuid import UUID

from pydantic import BaseModel

from src.app import App
from src.contacts import save_contact
from src.errors import PermanentError
from src.llm import DATA_RULE, as_data
from src.scraper.html import Page, email_matches_name, normalize

_CHUNK = 30_000


class FoundPerson(BaseModel):
    full_name: str
    title: str | None
    is_wanted: bool
    email: str | None
    profile_url: str | None


class People(BaseModel):
    people: list[FoundPerson]


def _chunks(text: str) -> Iterator[str]:
    part: list[str] = []
    size = 0
    for line in text.splitlines():
        if part and size + len(line) > _CHUNK:
            yield "\n".join(part)
            part, size = part[-3:], sum(map(len, part[-3:]))
        part.append(line[:_CHUNK])
        size += len(line) + 1
    if part:
        yield "\n".join(part)


def _name_on_page(name: str, page_text: str) -> bool:
    name = normalize(name)
    words = name.split()
    if len(words) < 2:
        return False
    return name in page_text or f"{words[-1]}, {' '.join(words[:-1])}" in page_text


async def find_people(app: App, page: Page, kind: str) -> list[FoundPerson]:
    """Ask Claude who is listed, then keep only details that really appear on the page."""
    if len(page.text) < 200:
        raise PermanentError(
            f"{page.url} has almost no readable text, so it probably needs JavaScript. "
            "Add these people with the 'add' or 'import' command instead."
        )
    people: dict[str, FoundPerson] = {}
    for chunk in _chunks(page.linked_text):
        answer = await app.llm.ask(
            People,
            system=(
                f"List the people on this web page. {DATA_RULE}\n"
                "Copy names, emails and links exactly as printed; links appear in <angle "
                "brackets>. Use null for anything not shown. Never guess an email.\n"
                f"Set is_wanted to true only for someone who is currently a {kind}. It is false "
                "for emeritus or former members, staff, students, advisors and people merely "
                "mentioned."
            ),
            prompt=f"Page address: {page.url}\n\n" + as_data("page", chunk),
            smart=False,
        )
        for person in answer.people:
            people.setdefault(normalize(person.full_name), person)

    page_text = normalize(page.text)
    kept = [p for p in people.values() if p.is_wanted and _name_on_page(p.full_name, page_text)]
    uses = Counter(p.email.lower() for p in kept if p.email)
    for p in kept:
        p.email = p.email.lower() if p.email else None
        if p.email and (p.email not in page.emails or uses[p.email] > 1):
            p.email = None
        if p.profile_url not in page.links:
            p.profile_url = None
    return kept


async def scan(app: App, source_id: UUID) -> None:
    source = await app.db.fetchrow("SELECT * FROM sources WHERE id = $1", source_id)
    if source is None:
        return
    url: str | None = source["url"]
    visited: set[str] = set()
    total = 0
    while url and url not in visited and len(visited) < app.settings.max_directory_pages:
        visited.add(url)
        page = await app.web.fetch(url)
        for p in await find_people(app, page, source["kind"]):
            total += 1
            trust = None
            if p.email:
                trust = "matched" if email_matches_name(p.email, p.full_name) else "unmatched"
            contact_id = await save_contact(
                app.db,
                org_id=source["organization_id"],
                kind=source["kind"],
                name=" ".join(p.full_name.split()),
                source_id=source_id,
                title=p.title[:120] if p.title else None,
                email=p.email,
                email_trust=trust,
                profile_url=p.profile_url,
            )
            if contact_id:
                await app.queue.enqueue("research", contact_id)
        url = page.next_url
    if total == 0:
        raise PermanentError(f"Found no {source['kind']}s on {source['url']}")
    await app.db.execute("UPDATE sources SET error = NULL WHERE id = $1", source_id)

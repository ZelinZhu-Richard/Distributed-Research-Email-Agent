"""Storing people and organizations."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from src.db.pool import Database
from src.errors import FatalError
from src.scraper.html import normalize

# Sites that host many organizations, so the address says nothing about which one.
SHARED_SITES = frozenset(
    "linkedin.com x.com twitter.com github.com ycombinator.com crunchbase.com medium.com "
    "substack.com notion.site instagram.com facebook.com youtube.com scholar.google.com "
    "sites.google.com".split()
)


def site_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


async def save_org(db: Database, *, name: str | None, url: str | None) -> UUID:
    """Find or create an organization. Each department site counts as its own."""
    domain = site_of(url) if url else ""
    if domain in SHARED_SITES:
        domain = ""
    if not domain:
        domain = re.sub(r"[^a-z0-9]+", "-", normalize(name or "")).strip("-")
    if not domain:
        raise FatalError(f"Say which organization this is with --org (the link is {url})")
    org_id: UUID = await db.fetchval(
        """
        INSERT INTO organizations (name, domain) VALUES ($1, $2)
        ON CONFLICT (domain) DO UPDATE SET name = CASE WHEN $3 THEN $1 ELSE organizations.name END
        RETURNING id
        """,
        name or domain, domain, bool(name),
    )  # fmt: skip
    return org_id


async def save_contact(
    db: Database, *, org_id: UUID, kind: str, name: str, **extra: Any
) -> UUID | None:
    """Add a person. Returns None if we already have them (same email, or same name and place)."""
    row = {"organization_id": org_id, "kind": kind, "full_name": name, **extra}
    columns = ", ".join(row)
    slots = ", ".join(f"${i}" for i in range(1, len(row) + 1))
    new_id: UUID | None = await db.fetchval(
        f"INSERT INTO contacts ({columns}) VALUES ({slots}) ON CONFLICT DO NOTHING RETURNING id",
        *row.values(),
    )
    return new_id


async def load_contact(db: Database, contact_id: UUID) -> Any:
    return await db.fetchrow(
        """
        SELECT c.*, o.name AS org_name, o.domain
        FROM contacts c JOIN organizations o ON o.id = c.organization_id
        WHERE c.id = $1
        """,
        contact_id,
    )


async def set_status(
    db: Database, contact_id: UUID, status: str, reason: str | None = None
) -> None:
    await db.execute(
        "UPDATE contacts SET status = $2, status_reason = $3 WHERE id = $1 AND status <> 'dropped'",
        contact_id, status, reason,
    )  # fmt: skip


async def load_sources(db: Database, contact: Any) -> dict[str, str]:
    """What we know about this person, keyed the way drafts cite it."""
    rows = await db.fetch(
        "SELECT source_id, content FROM evidence WHERE contact_id = $1 ORDER BY source_id",
        contact["id"],
    )
    sources = {r["source_id"]: r["content"] for r in rows}
    if contact["notes"]:
        sources["NOTES"] = contact["notes"]
    return sources

"""Recent papers from OpenAlex, only when the author is identified without doubt.

Praising someone for a namesake's paper is worse than mentioning no paper, so any ambiguity
returns nothing.
"""

from __future__ import annotations

from typing import Any

from src.scraper.client import WebClient
from src.scraper.html import normalize

API = "https://api.openalex.org"


def _same_institution(author: dict[str, Any], domain: str, org_name: str) -> bool:
    names = [i.get("display_name") or "" for i in author.get("last_known_institutions") or []]
    school = domain.removesuffix(".edu").rsplit(".", 1)[-1]
    for name in map(normalize, names):
        words = name.replace("-", " ").split()
        acronym = "".join(w[0] for w in words if w not in ("of", "the", "at", "and", "in"))
        if name and (name in normalize(org_name) or normalize(org_name) in name):
            return True
        if domain.endswith(".edu") and (school in words or school == acronym):
            return True
    return False


async def recent_papers(
    web: WebClient, api_key: str, name: str, domain: str, org_name: str, base: str = API
) -> str | None:
    found: Any = await web.get_json(
        f"{base}/authors", {"search": name, "per_page": "10", "api_key": api_key}
    )
    matches = [
        a
        for a in found.get("results", [])
        if normalize(a.get("display_name") or "") == normalize(name)
        and _same_institution(a, domain, org_name)
    ]
    if len(matches) != 1:
        return None
    author_id = matches[0]["id"].rsplit("/", 1)[-1]
    works: Any = await web.get_json(
        f"{base}/works",
        {
            "filter": f"authorships.author.id:{author_id}",
            "sort": "publication_date:desc",
            "per_page": "5",
            "select": "title,publication_year",
            "api_key": api_key,
        },
    )
    lines = [
        f"{w['title']} ({w['publication_year']})"
        for w in works.get("results", [])
        if w.get("title")
    ]
    return "Recent papers:\n" + "\n".join(lines) if lines else None

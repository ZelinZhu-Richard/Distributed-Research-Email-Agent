"""Turn a web page into text a model can read and facts that code can check against."""

from __future__ import annotations

import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_AT = re.compile(r"\s*[\[({]\s*at\s*[\])}]\s*", re.IGNORECASE)
_DOT = re.compile(r"\s*[\[({]\s*dot\s*[\])}]\s*", re.IGNORECASE)
_NEXT = re.compile(r"^(next( page)?|›|»|next [›»>])$", re.IGNORECASE)


@dataclass(frozen=True)
class Page:
    url: str
    text: str
    linked_text: str  # same text, but each link is followed by its address
    links: frozenset[str]
    emails: frozenset[str]
    next_url: str | None


def normalize(text: str) -> str:
    """Lowercase, flatten accents/quotes/dashes and whitespace, for forgiving comparison."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[‘’`´]", "'", text)
    text = re.sub(r"[“”]", '"', text)
    text = re.sub(r"[‐-―]", "-", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def is_public_url(url: str) -> bool:
    """True for http(s) links that don't point back into your own machine or network."""
    try:
        parts = urlparse(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host:
        return False
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return "." in host


def find_emails(text: str) -> set[str]:
    readable = _DOT.sub(".", _AT.sub("@", text))
    return {m.lower() for m in _EMAIL.findall(readable)}


def _lines(soup: BeautifulSoup) -> str:
    lines = (" ".join(line.split()) for line in soup.get_text("\n").splitlines())
    return "\n".join(line for line in lines if line)


def parse_page(html: str, url: str) -> Page:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()

    next_url: str | None = None
    for a in soup.find_all(["a", "link"], href=True):
        rel = str(a.get("rel") or "").lower()
        if "next" in rel or _NEXT.match(a.get_text(strip=True)):
            next_url = urljoin(url, str(a["href"]))
            break

    for tag in soup(["nav", "footer"]):
        tag.decompose()
    text = _lines(soup)

    links: set[str] = set()
    emails = find_emails(text)
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.lower().startswith("mailto:"):
            found = find_emails(unquote(href[7:].split("?")[0]))
            emails |= found
            a.append(f" <{', '.join(sorted(found))}>" if found else "")
            continue
        try:
            target = urljoin(url, href).split("#")[0]
        except ValueError:
            continue
        if target.startswith(("http://", "https://")) and target != url:
            links.add(target)
            a.append(f" <{target}>")
    return Page(url, text, _lines(soup), frozenset(links), frozenset(emails), next_url)


_ROLE_ACCOUNTS = frozenset(
    "admin admissions careers contact dept frontdesk hello help hr info jobs mail media "
    "office press privacy registrar sales security support team webmaster".split()
)


def email_matches_name(email: str, name: str) -> bool:
    """Does the address plausibly belong to this person (jane.doe, jdoe, doej, jane)?"""
    local = re.sub(r"[^a-z]", "", normalize(email.split("@")[0]))
    words = [w for w in re.findall(r"[a-z]+", normalize(name)) if len(w) > 1]
    if not local or not words or local in _ROLE_ACCOUNTS:
        return False
    if any(len(w) >= 4 and w in local for w in words):
        return True
    first, last = words[0], words[-1]
    return local in {first, last, first + last, last + first, first[0] + last, last + first[0]}

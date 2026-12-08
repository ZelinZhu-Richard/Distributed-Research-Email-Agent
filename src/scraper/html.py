"""Turn a web page into text a model can read and facts that code can check against."""

from __future__ import annotations

import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote, urljoin

from bs4 import BeautifulSoup
from yarl import URL

_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")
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


def is_public_address(address: str) -> bool:
    """True for an IP address on the public internet, including an IPv4 address inside IPv6."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if not ip.is_global or ip.is_multicast:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is None and ip in _NAT64:
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None:
            return is_public_address(str(inner))
    return True


def is_public_url(url: str) -> bool:
    """True for http(s) links that don't point back into your own machine or network.

    Reads the host the way aiohttp will, so lookalikes such as full-width digits are caught.
    A name can still resolve to a private address: WebClient checks every address it connects to.
    """
    try:
        parts = URL(url)
    except ValueError:
        return False
    host = (parts.raw_host or "").lower().rstrip(".")
    if parts.scheme not in ("http", "https") or not host:
        return False
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return False
    labels = host.split(".")
    if ":" in host or all(_NUMERIC_LABEL.fullmatch(label) for label in labels):
        # An IP address. Shorthand forms that the OS would accept, like 127.1, don't parse here.
        return is_public_address(host)
    return len(labels) > 1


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

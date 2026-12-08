"""Rules an email must pass, enforced by code rather than by asking a model nicely."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import BaseModel

from src.scraper.html import find_emails, normalize


class Claim(BaseModel):
    text: str  # the words in the email
    source_id: str  # where the fact comes from
    quote: str  # the exact words there that back it up


class Draft(BaseModel):
    subject: str
    body: str
    claims: list[Claim]


@dataclass(frozen=True)
class Rules:
    recipient: str
    max_words: int
    sources: dict[str, str]  # everything the email may rely on
    allowed_numbers_in: str  # extra text whose numbers are fine to use (your ask, their title)
    allowed_links: frozenset[str]
    never_say: tuple[str, ...]


_PLACEHOLDER = re.compile(r"\[[^\]\n]+\]|\{\{?[^}\n]+\}?\}|<[^>\n]+>|\bTODO\b|PENDING_PARSE")
URL = re.compile(r"(?:https?://|www\.)[^\s)>\]]+", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_ALWAYS_BANNED = ("world-renowned", "groundbreaking", "esteemed", "hope this email finds you")
_MIN_QUOTE = 8


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER.findall(URL.sub(" ", text))}


def check_draft(draft: Draft, rules: Rules) -> list[str]:
    """Every rule the draft breaks, worded so the writer can fix it."""
    problems: list[str] = []
    body = normalize(draft.body)
    everything = f"{draft.subject}\n{draft.body}"

    if not draft.subject.strip() or len(draft.subject) > 90 or "\n" in draft.subject:
        problems.append("The subject must be one line of 1 to 90 characters.")
    words = len(draft.body.split())
    if words > rules.max_words:
        problems.append(f"The body is {words} words; the limit is {rules.max_words}.")
    if found := _PLACEHOLDER.search(everything):
        problems.append(f"Unfilled placeholder: {found[0]!r}.")

    names = [w for w in re.findall(r"[a-z'-]+", normalize(rules.recipient)) if len(w) > 1]
    greeting = normalize(draft.body.strip().split("\n")[0])
    if names and not any(
        re.search(rf"\b{re.escape(n)}\b", greeting) for n in (names[0], names[-1])
    ):
        problems.append(f"The first line must greet {rules.recipient} by name.")

    for phrase in (*_ALWAYS_BANNED, *rules.never_say):
        if normalize(phrase) in normalize(everything):
            problems.append(f"Don't use the phrase {phrase!r}.")

    for url in URL.findall(everything):
        if url.rstrip(".,;:!?/") not in rules.allowed_links:
            problems.append(f"This link isn't one of the sender's own: {url}")
    if find_emails(everything):
        problems.append("Don't put email addresses in the message.")

    known = _numbers("\n".join(rules.sources.values()) + "\n" + rules.allowed_numbers_in)
    if made_up := _numbers(everything) - known:
        problems.append(f"These numbers aren't in any source: {', '.join(sorted(made_up))}.")

    if not any(not c.source_id.startswith("ME:") for c in draft.claims):
        problems.append("Cite at least one specific thing about the recipient.")
    for claim in draft.claims:
        if normalize(claim.text) not in body:
            problems.append(f"Claim text isn't in the body word for word: {claim.text!r}.")
        source = rules.sources.get(claim.source_id)
        if source is None:
            problems.append(f"There is no source called {claim.source_id!r}.")
        elif len(claim.quote.strip()) < _MIN_QUOTE or normalize(claim.quote) not in normalize(
            source
        ):
            problems.append(f"This quote isn't in {claim.source_id}: {claim.quote!r}.")
    return problems


# What check_draft and the second reader look for, as a person would read it. Each problem
# message above belongs to the first kind whose sign it contains.
_CHECK_KINDS = (
    ("greeting", "Greets them by name", ("must greet",)),
    ("length", "At most {max_words} words", ("words; the limit is",)),
    (
        "claims",
        "Every claim quotes a source",
        ("Claim text isn't", "This quote isn't", "There is no source called", "Cite at least"),
    ),
    ("numbers", "Every number appears in a source", ("numbers aren't in any source",)),
    ("links", "Links are only your own", ("link isn't one of the sender's",)),
    ("tone", "No pushy or banned phrases", ("Don't use the phrase",)),
    (
        "form",
        "No placeholders or stray addresses",
        ("Unfilled placeholder", "Don't put email addresses", "The subject must"),
    ),
)


def summarize_checks(problems: list[str], max_words: int) -> list[dict[str, str]]:
    """Each check a draft went through, with "passed", "failed" or "skipped".

    The second reader only reads drafts that pass every code check, so it is "skipped" when one
    failed.
    """
    left = list(problems)
    summary: list[dict[str, str]] = []
    for key, label, signs in _CHECK_KINDS:
        hits = [p for p in left if any(sign in p for sign in signs)]
        left = [p for p in left if p not in hits]
        state = "failed" if hits else "passed"
        summary.append({"key": key, "label": label.format(max_words=max_words), "state": state})
        summary[-1]["detail"] = " ".join(hits)
    unsupported = [p for p in left if p.startswith("Unsupported:")]
    other = [p for p in left if not p.startswith("Unsupported:")]
    code_failed = other or any(s["state"] == "failed" for s in summary)
    review = "failed" if unsupported else "skipped" if code_failed else "passed"
    summary.append(
        {
            "key": "review",
            "label": "A second reader found nothing unsupported",
            "state": review,
            "detail": " ".join(unsupported),
        }
    )
    if other:
        summary.append(
            {"key": "other", "label": "Other checks", "state": "failed", "detail": " ".join(other)}
        )
    return summary

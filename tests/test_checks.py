import pytest

from src.checks import Claim, Draft, Rules, check_draft

RULES = Rules(
    recipient="Jane Q. Doe",
    max_words=60,
    sources={
        "THEM:1": "Jane Doe studies “uncertainty in forecasts” and won 3 awards.",
        "ME:tool": "I built a tool (https://me.example.com/tool).",
    },
    allowed_numbers_in="A 15-minute call in summer 2027.",
    allowed_links=frozenset({"https://me.example.com/tool"}),
    never_say=("passionate about",),
)
CLAIMS = [
    Claim(text="uncertainty in forecasts", source_id="THEM:1", quote="uncertainty in forecasts")
]


def problems(body, subject="Forecasts", claims=CLAIMS):
    return check_draft(Draft(subject=subject, body=body, claims=claims), RULES)


GOOD = (
    "Dear Professor Doe,\n\nI liked your uncertainty in forecasts work. "
    "Here is mine: https://me.example.com/tool. Could we talk for 15 minutes?"
)


def test_a_good_draft_passes():
    assert problems(GOOD) == []


@pytest.mark.parametrize(
    "change, expected",
    [
        (lambda b: b.replace("Doe", "Smith"), "greet"),
        (lambda b: b.replace("Doe", "PENDING_PARSE"), "placeholder"),
        (lambda b: b + " [your university]", "placeholder"),
        (lambda b: b + " I have 5 years of experience.", "numbers aren't in any source: 5"),
        (lambda b: b + " See https://evil.example.net/x", "isn't one of the sender's own"),
        (lambda b: b + " See www.evil.example.net", "isn't one of the sender's own"),
        (lambda b: b + " Write to boss@corp.com", "email addresses"),
        (lambda b: b + " I am Passionate About this.", "passionate about"),
        (lambda b: b + " Your groundbreaking work.", "groundbreaking"),
        (lambda b: b + " word" * 60, "the limit is 60"),
        (lambda b: b.replace("uncertainty in forecasts", "certainty"), "word for word"),
    ],
)
def test_bad_bodies_are_caught(change, expected):
    assert any(expected in p for p in problems(change(GOOD)))


@pytest.mark.parametrize("subject", ["", "x" * 91, "Hi\nBcc: everyone@corp.com"])
def test_bad_subjects_are_caught(subject):
    assert any("subject" in p for p in problems(GOOD, subject=subject))


@pytest.mark.parametrize(
    "claim, expected",
    [
        (Claim(text="Could we talk", source_id="THEM:9", quote="anything here"), "no source"),
        (Claim(text="Could we talk", source_id="THEM:1", quote="won 9 awards"), "isn't in THEM:1"),
        (Claim(text="Could we talk", source_id="THEM:1", quote=""), "isn't in THEM:1"),
    ],
)
def test_fake_citations_are_caught(claim, expected):
    assert any(expected in p for p in problems(GOOD, claims=[*CLAIMS, claim]))


def test_must_say_something_about_the_recipient():
    only_me = [Claim(text="Here is mine", source_id="ME:tool", quote="I built a tool")]
    assert any("about the recipient" in p for p in problems(GOOD, claims=only_me))


def test_accents_and_quote_styles_do_not_cause_false_alarms():
    rules = Rules("José Núñez", 60, {"THEM:1": "José’s lab — “robots”"}, "", frozenset(), ())
    draft = Draft(
        subject="Robots",
        body="Dear Professor Nunez,\n\nI liked José's lab.",
        claims=[Claim(text="José's lab", source_id="THEM:1", quote="Jose's lab")],
    )
    assert check_draft(draft, rules) == []

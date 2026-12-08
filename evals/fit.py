"""How well does the fit scorer agree with you?"""

from __future__ import annotations

from math import sqrt
from pathlib import Path

import yaml
from pydantic import BaseModel, TypeAdapter

from src.app import App
from src.errors import FatalError
from src.stages.research import judge_fit


class Case(BaseModel):
    name: str
    kind: str
    about: str
    contact: bool  # would you personally email them?


def wilson(hits: int, n: int) -> tuple[float, float]:
    """95% interval for a proportion. Stays honest at the small sizes used here."""
    if n == 0:
        return 0.0, 1.0
    z, p = 1.96, hits / n
    middle = p + z * z / (2 * n)
    spread = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return (middle - spread) / scale, (middle + spread) / scale


def _line(label: str, hits: int, n: int) -> str:
    low, high = wilson(hits, n)
    return f"{label}: {hits}/{n}  (95% interval {low:.0%} to {high:.0%})"


async def evaluate(app: App, path: Path) -> None:
    cases = TypeAdapter(list[Case]).validate_python(yaml.safe_load(path.read_text("utf-8")))
    picked_right = picked = wanted = 0
    for case in cases:
        fit = await judge_fit(app, kind=case.kind, name=case.name, about=case.about)
        if fit is None:
            raise FatalError(f"profile.yaml has no goal for a {case.kind}")
        chose = fit.score >= app.settings.min_fit
        picked += chose
        wanted += case.contact
        picked_right += chose and case.contact
        if chose != case.contact:
            print(f"Disagree on {case.name}: scored {fit.score}. {fit.reason}")
    print(_line("\nPrecision, people it picked that you'd email", picked_right, picked))
    print(_line("Recall, people you'd email that it picked", picked_right, wanted))

"""Who you are, what you want, and how to write to each kind of person."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from src.errors import FatalError

_ID = r"^[a-z0-9][a-z0-9-]*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact(_Strict):
    """Something true about you that an email may mention."""

    id: str = Field(pattern=_ID)
    text: str = Field(min_length=10)
    link: str | None = None


class Goal(_Strict):
    """Something you want, and the kinds of people you'd ask."""

    id: str = Field(pattern=_ID)
    people: list[str] = Field(alias="for", min_length=1)
    want: str = Field(min_length=10)
    ask: str = Field(min_length=10)
    good_fit: str = ""


class Profile(_Strict):
    name: str = Field(min_length=1)
    intro: str = Field(min_length=10)
    sign_off: str = Field(min_length=1)
    reply_to: str | None = None
    voice: str = ""
    never_say: list[str] = []
    facts: list[Fact] = Field(min_length=1)
    goals: list[Goal] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Profile:
        for label, ids in (
            ("fact", [f.id for f in self.facts]),
            ("goal", [g.id for g in self.goals]),
        ):
            repeated = {i for i in ids if ids.count(i) > 1}
            if repeated:
                raise ValueError(f"repeated {label} id: {', '.join(sorted(repeated))}")
        return self

    def goals_for(self, kind: str, chosen: str | None = None) -> list[Goal]:
        if chosen:
            return [g for g in self.goals if g.id == chosen]
        return [g for g in self.goals if kind in g.people]

    def sources(self) -> dict[str, str]:
        """Everything an email may say about you, keyed the way drafts cite it."""
        facts = {f"ME:{f.id}": f.text + (f" ({f.link})" if f.link else "") for f in self.facts}
        return {"ME:intro": self.intro, **facts}


class Playbook(_Strict):
    kind: str
    max_words: int = Field(default=150, ge=40, le=400)
    guidance: str


def load_profile(path: Path) -> Profile:
    if not path.exists():
        raise FatalError(f"No {path}. Copy profile.example.yaml to {path} and fill it in.")
    try:
        return Profile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (yaml.YAMLError, ValidationError) as exc:
        raise FatalError(f"{path} has a problem:\n{exc}") from exc


def load_playbooks(folder: Path) -> dict[str, Playbook]:
    books: dict[str, Playbook] = {}
    for path in sorted(folder.glob("*.md")):
        match = re.match(r"^---\n(.*?)\n---\n(.*)$", path.read_text(encoding="utf-8"), re.DOTALL)
        if not match:
            raise FatalError(f"{path} needs a '---' header block")
        header = yaml.safe_load(match[1]) or {}
        try:
            books[path.stem] = Playbook(kind=path.stem, guidance=match[2].strip(), **header)
        except (TypeError, ValidationError) as exc:
            raise FatalError(f"{path} has a problem:\n{exc}") from exc
    if not books:
        raise FatalError(f"No playbooks found in {folder}/")
    return books

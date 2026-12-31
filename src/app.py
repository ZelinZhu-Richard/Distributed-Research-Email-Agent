"""Everything a job needs, bundled together."""

from __future__ import annotations

from dataclasses import dataclass

from src.config import Settings
from src.db.pool import Database
from src.llm import LLM
from src.mailer import Mailer
from src.profile import Playbook, Profile
from src.queue import JobQueue
from src.scraper.client import WebClient


@dataclass
class App:
    settings: Settings
    db: Database
    queue: JobQueue
    profile: Profile
    playbooks: dict[str, Playbook]
    llm: LLM
    web: WebClient
    mailer: Mailer

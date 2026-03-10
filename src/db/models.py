"""Pydantic models that mirror the PostgreSQL schema.

These are the canonical data transfer objects for all database operations.
Every row returned from asyncpg is validated through these models before
being passed to the rest of the application.
"""

from __future__ import annotations

import enum
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


# ── Enumerations ──────────────────────────────────────────────────────────


class OutreachStatus(str, enum.Enum):
    """Finite-state machine for outreach lifecycle."""

    PENDING = "pending"
    SCRAPED = "scraped"
    PARSED = "parsed"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    EMAIL_DRAFTED = "email_drafted"
    EMAIL_SENT = "email_sent"
    REPLIED = "replied"
    BOUNCED = "bounced"
    OPTED_OUT = "opted_out"


class ScrapeStatus(str, enum.Enum):
    """Status of a scrape target URL."""

    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Database Row Models ───────────────────────────────────────────────────


class University(BaseModel):
    """A research university tracked by the system."""

    id: UUID
    name: str = Field(..., min_length=1, max_length=256)
    domain: str = Field(..., min_length=1, max_length=256)
    ranking_tier: str | None = Field(default=None, max_length=16)
    created_at: datetime
    updated_at: datetime


class Professor(BaseModel):
    """An individual faculty member."""

    id: UUID
    university_id: UUID
    full_name: str = Field(..., min_length=1, max_length=512)
    email: str | None = Field(default=None, max_length=512)
    department: str | None = Field(default=None, max_length=256)
    title: str | None = Field(default=None, max_length=256)
    profile_url: str | None = Field(default=None, max_length=2048)
    raw_html: str | None = Field(default=None)
    parsed_bio: str | None = Field(default=None)
    created_at: datetime
    updated_at: datetime


class ResearchInterest(BaseModel):
    """A normalised research topic linked to a professor."""

    id: UUID
    professor_id: UUID
    topic: str = Field(..., min_length=1, max_length=512)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str = Field(default="scraped", max_length=64)
    created_at: datetime


class OutreachRecord(BaseModel):
    """Tracks the outreach lifecycle for a single professor."""

    id: UUID
    professor_id: UUID
    status: OutreachStatus = Field(default=OutreachStatus.PENDING)
    evaluation_score: int | None = Field(default=None, ge=1, le=10)
    evaluation_reasoning: str | None = None
    reference_paper: str | None = None
    email_subject: str | None = None
    email_body: str | None = None
    last_error: str | None = None
    sent_at: datetime | None = None
    opened_at: datetime | None = None
    replied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ScrapeTarget(BaseModel):
    """A URL queued for scraping (e.g. a faculty directory page)."""

    id: UUID
    university_id: UUID
    url: str = Field(..., min_length=1, max_length=2048)
    page_type: str = Field(default="faculty_directory", max_length=64)
    status: ScrapeStatus = Field(default=ScrapeStatus.QUEUED)
    retry_count: int = Field(default=0, ge=0)
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime

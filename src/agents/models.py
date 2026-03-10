"""Pydantic models for LLM structured outputs.

These schemas are mirrored as Anthropic tool ``input_schema`` definitions
so the model is forced to return JSON that validates against them.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


# ── Evaluator Agent output ────────────────────────────────────────────────


class EvaluationResult(BaseModel):
    """Structured output from the Evaluator Agent."""

    alignment_score: int = Field(
        ..., ge=1, le=10,
        description="Research alignment score: 1 (no match) to 10 (perfect overlap)",
    )
    reasoning: str = Field(
        ..., min_length=1,
        description="Evidence-based explanation of the score",
    )
    key_topics: list[str] = Field(
        ..., min_length=1,
        description="Research topics identified in the professor's profile",
    )
    notable_papers: list[str] = Field(
        default_factory=list,
        description="Specific papers or projects mentioned in the profile",
    )


# ── Writer Agent output ──────────────────────────────────────────────────


class DraftEmail(BaseModel):
    """Structured output from the Writer Agent."""

    subject: str = Field(
        ..., min_length=1, max_length=256,
        description="Email subject line",
    )
    body: str = Field(
        ..., min_length=1,
        description="Complete email body text",
    )
    reference_paper: str = Field(
        ..., min_length=1,
        description="The specific paper or project referenced in the email",
    )


# ── Internal transfer objects ─────────────────────────────────────────────


class ProfessorContext(BaseModel):
    """Assembled context about a professor, passed between agents."""

    full_name: str
    email: str | None = None
    department: str | None = None
    title: str | None = None
    university_name: str
    profile_url: str | None = None
    bio_text: str = Field(
        ..., min_length=1,
        description="Cleaned text extracted from the faculty page",
    )


class UserProfile(BaseModel):
    """The applicant's profile, injected into the Writer Agent prompt."""

    full_name: str
    email: str
    university: str
    department: str
    degree_level: str
    research_interests: str

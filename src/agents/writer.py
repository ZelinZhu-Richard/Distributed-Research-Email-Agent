"""Writer Agent — drafts personalised cold outreach emails.

Receives the professor's context and the user's profile, then produces
a concise, specific cold email via forced tool-use.
"""

from __future__ import annotations

import logging
from typing import Any

from src.agents.llm_client import LLMClient
from src.agents.models import DraftEmail, ProfessorContext, UserProfile

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────────────

WRITER_SYSTEM_PROMPT = """\
You are a professional academic email writer.  Your task is to draft a
concise, compelling cold email from a student to a university professor
requesting a summer research opportunity.

Hard requirements:
  1. The email MUST reference one specific paper, project, or research
     area from the professor's profile.  This proves the email is not a
     generic template.  Use the exact title or description found in the
     provided context — do not fabricate.
  2. Keep the body under 200 words.  Professors receive hundreds of
     emails; brevity is respect.
  3. Tone: professional but warm.  Not stiff, not casual.  No flattery,
     no superlatives ("world-renowned", "groundbreaking").
  4. Do NOT fabricate any details about the professor, their lab, or
     their publications.  Only reference facts present in the context.

Structure:
  1. One-sentence introduction: who you are (name, institution, program).
  2. Why you are writing: what specifically interests you about their
     work (cite the paper/project).
  3. Your relevant background or skills (1-2 sentences max).
  4. A clear, direct ask: summer research opportunity.
  5. Professional closing.

Subject line: short, specific, and professional.  Include the research
area, not generic phrases like "Research Opportunity" alone.
"""

# ── Tool schema (mirrors DraftEmail) ──────────────────────────────────────

_TOOL_NAME = "draft_outreach_email"
_TOOL_DESCRIPTION = (
    "Produce the final outreach email including subject, body, and the "
    "specific paper or project referenced."
)
_TOOL_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "subject": {
            "type": "string",
            "maxLength": 256,
            "description": "Email subject line — short, specific, professional.",
        },
        "body": {
            "type": "string",
            "description": (
                "Complete email body.  Under 200 words.  Must reference "
                "a specific paper or project from the professor's profile."
            ),
        },
        "reference_paper": {
            "type": "string",
            "description": (
                "The exact title or description of the paper/project "
                "referenced in the email body."
            ),
        },
    },
    "required": ["subject", "body", "reference_paper"],
}


class WriterAgent:
    """Async agent that drafts personalised outreach emails."""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def draft(
        self,
        professor: ProfessorContext,
        user: UserProfile,
        evaluation_reasoning: str,
        notable_papers: list[str],
    ) -> DraftEmail:
        """Draft a cold outreach email for *professor*.

        Parameters
        ----------
        professor:
            Assembled context about the target professor.
        user:
            The applicant's profile information.
        evaluation_reasoning:
            The Evaluator Agent's reasoning (gives the Writer context on
            *why* this professor was selected).
        notable_papers:
            Papers/projects extracted by the Evaluator, to guide the
            Writer toward specific references.

        Returns
        -------
        DraftEmail
            Validated email draft with subject, body, and reference.
        """
        papers_section = "\n".join(f"  - {p}" for p in notable_papers) if notable_papers else "  (none listed)"

        user_message = (
            f"## Professor Information\n"
            f"Name: {professor.full_name}\n"
            f"University: {professor.university_name}\n"
            f"Department: {professor.department or 'N/A'}\n"
            f"Title: {professor.title or 'N/A'}\n\n"
            f"### Research Profile\n"
            f"{professor.bio_text}\n\n"
            f"### Notable Papers / Projects\n"
            f"{papers_section}\n\n"
            f"### Why This Professor Was Selected\n"
            f"{evaluation_reasoning}\n\n"
            f"---\n\n"
            f"## Student (Email Author) Profile\n"
            f"Name: {user.full_name}\n"
            f"Email: {user.email}\n"
            f"University: {user.university}\n"
            f"Department: {user.department}\n"
            f"Degree: {user.degree_level}\n"
            f"Research Interests: {user.research_interests}\n"
        )

        raw: dict = await self._llm.structured_call(
            system_prompt=WRITER_SYSTEM_PROMPT,
            user_message=user_message,
            tool_name=_TOOL_NAME,
            tool_description=_TOOL_DESCRIPTION,
            input_schema=_TOOL_INPUT_SCHEMA,
        )

        draft = DraftEmail.model_validate(raw)

        logger.info(
            "Email drafted",
            extra={
                "professor": professor.full_name,
                "subject": draft.subject,
                "body_words": len(draft.body.split()),
                "reference": draft.reference_paper,
            },
        )
        return draft

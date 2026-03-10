"""Evaluator Agent — scores research alignment between a professor and the user.

Takes a professor's cleaned bio/publications text and the user's research
interests, then returns a strict ``EvaluationResult`` via forced tool-use.
"""

from __future__ import annotations

import logging
from typing import Any

from src.agents.llm_client import LLMClient
from src.agents.models import EvaluationResult

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────────────

EVALUATOR_SYSTEM_PROMPT = """\
You are a research-alignment evaluator for an academic outreach system.

Your job: analyse a professor's research profile and determine how well
their work aligns with a student's stated research interests.

You will receive:
  1. The professor's bio, research description, and/or publications
     (extracted from their faculty webpage).
  2. The student's research interests.

Evaluation rules:
  - Score from 1 to 10.
      9-10  Direct overlap — the professor actively publishes in the
            student's area of interest.
      7-8   Strong relevance — closely related fields with clear
            methodological or thematic connections.
      5-6   Moderate relevance — some shared themes but different
            primary focus.
      3-4   Weak relevance — tangentially related at best.
      1-2   No meaningful connection.
  - Be precise and evidence-based.
  - Only cite topics and papers that actually appear in the provided text.
  - Do NOT hallucinate, infer, or fabricate any papers or topics that
    are not explicitly present in the input.
  - When in doubt, score conservatively.
"""

# ── Tool schema (mirrors EvaluationResult) ────────────────────────────────

_TOOL_NAME = "research_alignment_evaluation"
_TOOL_DESCRIPTION = (
    "Record the structured evaluation of a professor's research alignment "
    "with the student's interests."
)
_TOOL_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "alignment_score": {
            "type": "integer",
            "minimum": 1,
            "maximum": 10,
            "description": (
                "Research alignment score: 1 = no match, 10 = perfect overlap."
            ),
        },
        "reasoning": {
            "type": "string",
            "description": (
                "Evidence-based explanation of the score.  Reference specific "
                "topics, methods, or papers from the professor's profile."
            ),
        },
        "key_topics": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "List of research topics identified in the professor's profile."
            ),
        },
        "notable_papers": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Specific papers or projects explicitly mentioned in the profile.  "
                "Return an empty array if none are mentioned."
            ),
        },
    },
    "required": ["alignment_score", "reasoning", "key_topics", "notable_papers"],
}


class EvaluatorAgent:
    """Async agent that evaluates professor–student research alignment."""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def evaluate(
        self,
        professor_bio: str,
        user_research_interests: str,
    ) -> EvaluationResult:
        """Run the evaluator and return a validated ``EvaluationResult``.

        Parameters
        ----------
        professor_bio:
            Cleaned text extracted from the professor's faculty page
            (bio, research description, publication list).
        user_research_interests:
            The student's stated research interests (comma-separated or
            free-form text).

        Returns
        -------
        EvaluationResult
            Pydantic-validated structured evaluation.
        """
        user_message = (
            f"## Professor's Research Profile\n\n"
            f"{professor_bio}\n\n"
            f"---\n\n"
            f"## Student's Research Interests\n\n"
            f"{user_research_interests}"
        )

        raw: dict = await self._llm.structured_call(
            system_prompt=EVALUATOR_SYSTEM_PROMPT,
            user_message=user_message,
            tool_name=_TOOL_NAME,
            tool_description=_TOOL_DESCRIPTION,
            input_schema=_TOOL_INPUT_SCHEMA,
        )

        result = EvaluationResult.model_validate(raw)

        logger.info(
            "Evaluation complete",
            extra={
                "score": result.alignment_score,
                "topics": len(result.key_topics),
                "papers": len(result.notable_papers),
            },
        )
        return result

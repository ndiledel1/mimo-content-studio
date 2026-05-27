"""Quality assessment agent for MiMo Content Studio.

Evaluates content packages across multiple quality dimensions including
accuracy, engagement, clarity, and originality.  Produces structured
QualityReport objects with actionable feedback.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import ContentPackage, QualityReport

logger = logging.getLogger(__name__)


class QualityAgent(BaseAgent):
    """Agent that evaluates content quality across multiple dimensions.

    Uses the MiMo V2.5 Pro model to perform structured quality assessment
    of a ``ContentPackage``, returning a ``QualityReport`` with per-dimension
    scores and actionable feedback.

    Scoring dimensions (each 0.0 – 1.0):

    * **Accuracy** — factual correctness, source reliability.
    * **Engagement** — hook strength, storytelling, retention potential.
    * **Clarity** — logical flow, readability, jargon-free language.
    * **Originality** — fresh perspectives, creative expression.

    Attributes:
        min_score: Minimum overall score for automatic approval.
    """

    def __init__(self, config: AppConfig) -> None:
        """Initialise the QualityAgent.

        Args:
            config: Application configuration.
        """
        super().__init__(config)
        self.min_score: float = config.pipeline.min_quality_score
        self.model = config.mimo.model_pro
        logger.info("QualityAgent initialized (min_score=%.2f)", self.min_score)

    # ------------------------------------------------------------------
    # Prompts
    # ------------------------------------------------------------------

    def _build_system_prompt(self) -> str:
        """Build the system prompt for the quality assessor.

        Returns:
            System prompt string defining the evaluation role and output schema.
        """
        return (
            "You are an expert content quality assessor. You evaluate content "
            "across four key dimensions and provide structured scores and "
            "constructive feedback.\n\n"
            "Scoring dimensions (each 0.0 - 1.0):\n"
            "- accuracy: Factual correctness, source reliability, absence of "
            "misinformation\n"
            "- engagement: Hook strength, storytelling, audience retention "
            "potential, emotional resonance\n"
            "- clarity: Logical flow, readability, jargon-free language, "
            "clear structure\n"
            "- originality: Fresh perspectives, unique angles, creative "
            "expression, avoidance of clichés\n\n"
            "You MUST respond with valid JSON matching this schema:\n"
            "{\n"
            '  "overall_score": float,\n'
            '  "accuracy_score": float,\n'
            '  "engagement_score": float,\n'
            '  "clarity_score": float,\n'
            '  "originality_score": float,\n'
            '  "feedback": [string],\n'
            '  "suggestions": [string],\n'
            '  "approved": bool\n'
            "}\n\n"
            "The `approved` field should be true only if overall_score >= 0.7.\n"
            "Provide at least 2-3 feedback items and 2-3 actionable suggestions.\n"
            "Return ONLY valid JSON."
        )

    def _build_user_prompt(self, package: ContentPackage) -> str:
        """Build the user-facing evaluation prompt from a ContentPackage.

        Args:
            package: The content package to evaluate.

        Returns:
            Formatted prompt string for the LLM.
        """
        parts: list[str] = [
            "# Content Quality Review Request",
            f"Topic: {package.topic}",
            f"Content type: {package.content_type.value}",
            "",
        ]

        # Research summary
        if package.research:
            r = package.research
            parts.append("## Research")
            parts.append(f"Summary: {r.summary}")
            if r.key_facts:
                parts.append(f"Key facts: {'; '.join(r.key_facts[:5])}")
            parts.append(f"Confidence: {r.confidence_score:.2f}")
            parts.append("")

        # Script content
        if package.script:
            s = package.script
            parts.append("## Script")
            parts.append(f"Title: {s.title}")
            parts.append(f"Hook: {s.hook}")
            for sec in s.sections:
                parts.append(f"\n### {sec.title}")
                # Truncate long sections to stay within token limits
                content = sec.content[:1500]
                if len(sec.content) > 1500:
                    content += "..."
                parts.append(content)
            parts.append(f"\nConclusion: {s.conclusion}")
            parts.append(f"CTA: {s.call_to_action}")
            parts.append(f"Word count: {s.word_count}")
            parts.append("")

        # SEO metadata
        if package.seo:
            parts.append("## SEO")
            parts.append(f"Title: {package.seo.title}")
            parts.append(f"Meta: {package.seo.meta_description}")
            parts.append(f"SEO score: {package.seo.seo_score:.2f}")
            parts.append(f"Readability: {package.seo.readability_score:.2f}")
            parts.append("")

        parts.append(
            "Please evaluate this content and respond with the quality "
            "assessment JSON."
        )
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------

    def _parse_report(self, raw: str) -> QualityReport:
        """Parse the LLM response into a QualityReport.

        Falls back to sensible defaults when the response cannot be parsed.

        Args:
            raw: Raw LLM response text.

        Returns:
            Parsed QualityReport instance.
        """
        text = raw.strip()

        # Strip markdown code fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines).strip()

        try:
            data: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse quality JSON; using defaults")
            return QualityReport(
                overall_score=0.5,
                accuracy_score=0.5,
                engagement_score=0.5,
                clarity_score=0.5,
                originality_score=0.5,
                feedback=["Unable to parse quality assessment."],
                suggestions=["Re-run quality check with clearer content."],
                approved=False,
            )

        def _clamp(v: object, lo: float = 0.0, hi: float = 1.0) -> float:
            try:
                return max(lo, min(hi, float(v)))
            except (TypeError, ValueError):
                return 0.5

        overall = _clamp(data.get("overall_score"))
        return QualityReport(
            overall_score=overall,
            accuracy_score=_clamp(data.get("accuracy_score")),
            engagement_score=_clamp(data.get("engagement_score")),
            clarity_score=_clamp(data.get("clarity_score")),
            originality_score=_clamp(data.get("originality_score")),
            feedback=list(data.get("feedback", [])),
            suggestions=list(data.get("suggestions", [])),
            approved=overall >= self.min_score,
        )

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    async def run(self, package: ContentPackage) -> QualityReport:
        """Evaluate the quality of a ContentPackage.

        Args:
            package: The content package to assess.

        Returns:
            A ``QualityReport`` with per-dimension scores and feedback.

        Raises:
            Exception: If the API call fails after retries.
        """
        logger.info("QualityAgent: evaluating '%s'", package.topic)

        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": self._build_user_prompt(package)},
        ]

        raw = await self.client.chat(
            model=self.model,
            messages=messages,
            temperature=0.3,  # Low temperature for consistent scoring
        )

        # Normalise: chat() may return a string or an OpenAI response object
        if isinstance(raw, str):
            content = raw
        else:
            content = (
                raw.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )

        report = self._parse_report(content)

        logger.info(
            "QualityAgent: score=%.2f approved=%s",
            report.overall_score,
            report.approved,
        )
        return report

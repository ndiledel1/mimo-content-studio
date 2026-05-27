"""SEOAgent — generates SEO metadata using mimo-v2.5-pro."""

from __future__ import annotations

import json
import logging
from typing import Any

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import SEOResult
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


class SEOAgent(BaseAgent):
    """Agent that produces structured SEO metadata for content.

    Given a piece of content (text, title, or brief), this agent uses
    the ``mimo-v2.5-pro`` model to generate:

    * Primary & secondary keywords
    * Tags and hashtags
    * Meta description (<=160 chars)
    * SEO-friendly title suggestions
    * Open Graph / Twitter card descriptions
    """

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
        self.client = MiMoClient(config)
        self.model = config.models.get("pro", "mimo-v2.5-pro")

    # ------------------------------------------------------------------
    # Prompts
    # ------------------------------------------------------------------

    def _build_system_prompt(self) -> str:
        return (
            "You are an expert SEO content strategist. Given content metadata, return "
            "a JSON object with the following keys:\n"
            "  - primary_keywords: list of 3-5 primary keywords/phrases\n"
            "  - secondary_keywords: list of 5-10 secondary keywords\n"
            "  - tags: list of content tags (lowercase, no #)\n"
            "  - hashtags: list of hashtags (with # prefix)\n"
            "  - meta_description: string, <=160 characters, compelling CTA\n"
            "  - title_suggestions: list of 3 SEO-optimized title alternatives\n"
            "  - og_description: Open Graph description (<=200 chars)\n"
            "  - twitter_description: Twitter/X card description (<=200 chars)\n"
            "  - search_intent: 'informational', 'transactional', 'navigational', or 'commercial'\n"
            "Return ONLY valid JSON."
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        content: str,
        *,
        platform: str = "general",
        language: str = "en",
        extra_context: str | None = None,
    ) -> SEOResult:
        """Generate SEO metadata for *content*.

        Parameters
        ----------
        content:
            The text, title, or description to optimise.
        platform:
            Target platform (``"youtube"``, ``"tiktok"``, ``"blog"``, ``"general"``).
        language:
            ISO-639-1 language code.
        extra_context:
            Optional additional context (e.g. target audience).

        Returns
        -------
        SEOResult
            Structured SEO metadata ready for downstream use.
        """
        logger.info("SEOAgent generating metadata (platform=%s, lang=%s, len=%d)",
                     platform, language, len(content))

        user_message = self._build_user_message(content, platform, language, extra_context)

        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": user_message},
        ]

        raw = await self.client.chat(model=self.model, messages=messages)
        parsed = self._parse_json(raw)

        result = SEOResult(
            primary_keywords=parsed.get("primary_keywords", []),
            secondary_keywords=parsed.get("secondary_keywords", []),
            tags=parsed.get("tags", []),
            hashtags=parsed.get("hashtags", []),
            meta_description=parsed.get("meta_description", ""),
            title_suggestions=parsed.get("title_suggestions", []),
            og_description=parsed.get("og_description", ""),
            twitter_description=parsed.get("twitter_description", ""),
            search_intent=parsed.get("search_intent", "informational"),
        )

        logger.info("SEOAgent done — %d primary keywords, intent=%s",
                     len(result.primary_keywords), result.search_intent)
        return result

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _build_user_message(
        content: str,
        platform: str,
        language: str,
        extra_context: str | None,
    ) -> str:
        """Assemble the user prompt with contextual metadata."""
        parts = [
            f"Platform: {platform}",
            f"Language: {language}",
            "",
            "Content:",
            content,
        ]
        if extra_context:
            parts.extend(["", f"Additional context: {extra_context}"])
        return "\n".join(parts)

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        """Extract a JSON object from model output, tolerating markdown fences."""
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse SEO JSON response: %.300s", raw)
            return {}

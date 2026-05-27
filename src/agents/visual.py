"""VisualAgent — analyzes images and videos using mimo-v2.5 (omni/vision model)."""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Any

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import VisualAsset
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


class VisualAgent(BaseAgent):
    """Agent that analyzes visual assets (images/videos) via MiMo omni model.

    Supports both URL-based and base64-encoded media. Processes multiple
    assets concurrently and returns structured ``VisualAsset`` results.
    """

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
        self.client = MiMoClient(config)
        self.model = "mimo-v2.5"

    # ------------------------------------------------------------------
    # Prompts
    # ------------------------------------------------------------------

    def _build_system_prompt(self) -> str:
        return (
            "You are a visual-analysis assistant for social-media content creation. "
            "Given an image or video frame, return a JSON object with the following keys:\n"
            "  - description: concise summary of the visual content\n"
            "  - dominant_colors: list of hex color strings\n"
            "  - detected_objects: list of object labels\n"
            "  - mood: short mood/tone descriptor\n"
            "  - suggested_alt_text: accessible alt-text (<=120 chars)\n"
            "  - style_tags: list of style descriptors (e.g. 'minimalist', 'vibrant')\n"
            "Return ONLY valid JSON."
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, media_items: list[dict[str, Any]]) -> list[VisualAsset]:
        """Analyze a batch of visual assets.

        Parameters
        ----------
        media_items:
            Each dict must have either ``url`` (str) or ``b64`` (str) and
            an optional ``media_type`` key (``"image"`` or ``"video"``).

        Returns
        -------
        list[VisualAsset]
            One result per input item (order preserved).
        """
        logger.info("VisualAgent analysing %d assets", len(media_items))

        tasks = [self._analyze_single(item, idx) for idx, item in enumerate(media_items)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        assets: list[VisualAsset] = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error("Asset %d failed: %s", idx, result)
                assets.append(VisualAsset(
                    index=idx,
                    description=f"[analysis failed: {result}]",
                    dominant_colors=[],
                    detected_objects=[],
                    mood="unknown",
                    suggested_alt_text="",
                    style_tags=[],
                ))
            else:
                assets.append(result)

        logger.info("VisualAgent finished — %d/%d succeeded",
                     sum(1 for a in assets if "[analysis failed" not in a.description),
                     len(assets))
        return assets

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    async def _analyze_single(self, item: dict[str, Any], index: int) -> VisualAsset:
        """Send one asset to the MiMo omni model and parse the response."""
        media_type = item.get("media_type", "image")

        if "b64" in item:
            data_uri = self._to_data_uri(item["b64"], media_type)
            user_content: list[dict[str, Any]] = [
                {"type": "image_url", "image_url": {"url": data_uri}},
                {"type": "text", "text": f"Analyze this {media_type} and return the JSON object."},
            ]
        else:
            url = item["url"]
            user_content = [
                {"type": "image_url", "image_url": {"url": url}},
                {"type": "text", "text": f"Analyze this {media_type} and return the JSON object."},
            ]

        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": user_content},
        ]

        raw = await self.client.chat(model=self.model, messages=messages)
        parsed = self._parse_json_response(raw)

        return VisualAsset(
            index=index,
            description=parsed.get("description", ""),
            dominant_colors=parsed.get("dominant_colors", []),
            detected_objects=parsed.get("detected_objects", []),
            mood=parsed.get("mood", ""),
            suggested_alt_text=parsed.get("suggested_alt_text", ""),
            style_tags=parsed.get("style_tags", []),
        )

    @staticmethod
    def _to_data_uri(b64: str, media_type: str) -> str:
        """Convert raw base64 to a data-URI suitable for image_url."""
        mime = "video/mp4" if media_type == "video" else "image/png"
        if b64.startswith("data:"):
            return b64
        return f"data:{mime};base64,{b64}"

    def _parse_json_response(self, raw: str) -> dict[str, Any]:
        """Best-effort extraction of a JSON object from the model response."""
        import json

        text = raw.strip()
        # Strip markdown fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse JSON from model response: %s", raw[:200])
            return {}

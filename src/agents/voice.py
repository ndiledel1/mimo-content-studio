"""VoiceAgent — generates voiceovers using mimo-v2.5-tts series."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import VoiceOutput
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


class VoiceAgent(BaseAgent):
    """Agent that produces text-to-speech audio from scripts.

    Supports three modes via the MiMo TTS API:

    * **Standard TTS** — provide a voice ID and script.
    * **Voice cloning** — supply a reference audio sample.
    * **Voice design** — describe a voice persona in natural language.

    Returns a list of ``VoiceOutput`` objects (one per script segment).
    """

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
        self.client = MiMoClient(config)
        self.tts_model = "mimo-v2.5-tts"

    # ------------------------------------------------------------------
    # Prompts
    # ------------------------------------------------------------------

    def _build_system_prompt(self) -> str:
        return (
            "You are a script segmentation assistant. Given a raw voiceover script, "
            "return a JSON array of objects, each with:\n"
            "  - text: the segment text\n"
            "  - emotion: suggested delivery emotion (e.g. 'warm', 'excited', 'neutral')\n"
            "  - pause_after_ms: milliseconds of silence after the segment\n"
            "Keep segments between 2-4 sentences for natural pacing.\n"
            "Return ONLY a valid JSON array."
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        script: str,
        *,
        voice_id: str | None = None,
        clone_audio_b64: str | None = None,
        voice_description: str | None = None,
        output_format: str = "mp3",
    ) -> list[VoiceOutput]:
        """Generate voiceover audio from *script*.

        Exactly one of ``voice_id``, ``clone_audio_b64``, or ``voice_description``
        should be supplied. If none is given the provider default voice is used.

        Parameters
        ----------
        script:
            Full voiceover text.
        voice_id:
            Pre-built voice identifier.
        clone_audio_b64:
            Base64-encoded reference audio for voice cloning.
        voice_description:
            Natural-language voice persona (voice-design mode).
        output_format:
            Desired audio encoding (``"mp3"``, ``"wav"``, ``"ogg"``).

        Returns
        -------
        list[VoiceOutput]
            One ``VoiceOutput`` per script segment.
        """
        logger.info("VoiceAgent generating voiceover (%d chars)", len(script))

        # 1. Segment the script via the chat model
        segments = await self._segment_script(script)

        # 2. Generate audio for each segment (with concurrency cap)
        semaphore = asyncio.Semaphore(4)
        tasks = [
            self._synthesize_segment(
                seg, idx, semaphore,
                voice_id=voice_id,
                clone_audio_b64=clone_audio_b64,
                voice_description=voice_description,
                output_format=output_format,
            )
            for idx, seg in enumerate(segments)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        outputs: list[VoiceOutput] = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error("Segment %d synthesis failed: %s", idx, result)
                outputs.append(VoiceOutput(
                    segment_index=idx,
                    text=segments[idx].get("text", ""),
                    audio_b64="",
                    duration_seconds=0.0,
                    format=output_format,
                    error=str(result),
                ))
            else:
                outputs.append(result)

        logger.info("VoiceAgent produced %d audio segments", len(outputs))
        return outputs

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    async def _segment_script(self, script: str) -> list[dict[str, Any]]:
        """Ask the chat model to break *script* into TTS-friendly segments."""
        import json

        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": script},
        ]

        raw = await self.client.chat(
            model=self.config.models.get("pro", "mimo-v2.5-pro"),
            messages=messages,
        )

        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]

        try:
            segments = json.loads(text.strip())
        except json.JSONDecodeError:
            logger.warning("Segmentation parse failed; using single segment")
            segments = [{"text": script, "emotion": "neutral", "pause_after_ms": 0}]

        if isinstance(segments, dict):
            segments = [segments]
        return segments

    async def _synthesize_segment(
        self,
        segment: dict[str, Any],
        index: int,
        semaphore: asyncio.Semaphore,
        *,
        voice_id: str | None,
        clone_audio_b64: str | None,
        voice_description: str | None,
        output_format: str,
    ) -> VoiceOutput:
        """Call the TTS endpoint for a single segment."""
        async with semaphore:
            payload: dict[str, Any] = {
                "model": self.tts_model,
                "input": segment.get("text", ""),
                "emotion": segment.get("emotion", "neutral"),
                "output_format": output_format,
            }

            if voice_id:
                payload["voice_id"] = voice_id
            elif clone_audio_b64:
                payload["voice_clone_audio"] = clone_audio_b64
            elif voice_description:
                payload["voice_description"] = voice_description

            result = await self.client.tts(payload)

            return VoiceOutput(
                segment_index=index,
                text=segment.get("text", ""),
                audio_b64=result.get("audio_b64", ""),
                duration_seconds=result.get("duration_seconds", 0.0),
                format=output_format,
            )

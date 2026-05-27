"""Pipeline orchestrator for MiMo Content Studio.

Coordinates all agents (Research → Script → Visual → Voice → SEO → Quality)
in the optimal order, running independent stages in parallel via asyncio.
Tracks per-agent and aggregate metrics through AnalyticsTracker.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..config import AppConfig, load_config
from ..models.schemas import (
    ContentPackage,
    ContentType,
    QualityReport,
    SEOResult,
    VoiceOutput,
    VisualAsset,
    ContentScript,
    ResearchTopic,
)
from ..agents.research import ResearchAgent
from ..agents.script import ScriptAgent
from ..agents.visual import VisualAgent
from ..agents.voice import VoiceAgent
from ..agents.seo import SEOAgent
from ..agents.quality import QualityAgent
from ..utils.analytics import AnalyticsTracker

logger = logging.getLogger(__name__)

# Maximum number of retry attempts for a failed pipeline stage
MAX_STAGE_RETRIES = 2


class PipelineOrchestrator:
    """Orchestrates the full content-creation pipeline.

    Runs agents in dependency order and parallelises independent stages
    (Visual + Voice after Script).  Every stage is retried on failure;
    non-critical stages (Visual, Voice, SEO) are skipped gracefully
    if they ultimately fail.

    Dependency graph::

        Research
           │
         Script
          ╱   ╲
      Visual   Voice    ← parallel
          ╲   ╱
          SEO
           │
        Quality

    Attributes:
        config: Global application configuration.
        tracker: Analytics tracker for recording per-stage metrics.
    """

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        tracker: Optional[AnalyticsTracker] = None,
    ):
        """Initialise the orchestrator.

        Args:
            config: Application configuration.  Loaded from environment
                when not supplied.
            tracker: Analytics tracker instance.  One is created
                automatically when not supplied.
        """
        self.config = config or load_config()
        self.tracker = tracker or AnalyticsTracker(
            output_dir=self.config.pipeline.output_dir,
        )

        # Instantiate all agents up-front
        self.research_agent = ResearchAgent(self.config)
        self.script_agent = ScriptAgent(self.config)
        self.visual_agent = VisualAgent(self.config)
        self.voice_agent = VoiceAgent(self.config)
        self.seo_agent = SEOAgent(self.config)
        self.quality_agent = QualityAgent(self.config)

    # ------------------------------------------------------------------
    # Retry helper
    # ------------------------------------------------------------------

    async def _run_with_retry(
        self,
        stage_name: str,
        coro_factory,
        max_retries: int = MAX_STAGE_RETRIES,
        critical: bool = False,
    ):
        """Execute an async callable with retries on failure.

        Args:
            stage_name: Human-readable stage name for logging.
            coro_factory: A zero-arg callable that returns a fresh
                coroutine each invocation.
            max_retries: Maximum number of retry attempts.
            critical: If ``True``, re-raises the last exception instead
                of returning ``None``.

        Returns:
            The return value of the coroutine, or ``None`` on
            non-critical failure.

        Raises:
            RuntimeError: If a *critical* stage fails after all retries.
        """
        last_exc: Optional[Exception] = None
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    "[%s] attempt %d/%d", stage_name, attempt, max_retries,
                )
                return await coro_factory()
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "[%s] attempt %d failed: %s", stage_name, attempt, exc,
                )
                if attempt < max_retries:
                    backoff = 2 ** attempt
                    logger.info(
                        "[%s] retrying in %ds …", stage_name, backoff,
                    )
                    await asyncio.sleep(backoff)

        if critical:
            raise RuntimeError(
                f"{stage_name} failed after {max_retries} attempts: "
                f"{last_exc}"
            ) from last_exc

        logger.error(
            "[%s] all %d attempts failed; skipping stage.",
            stage_name,
            max_retries,
        )
        return None

    # ------------------------------------------------------------------
    # Data-extraction helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_visual_items(script: ContentScript) -> list[dict]:
        """Build a list of media-item dicts from script sections.

        Each section's ``visual_suggestions`` strings are collected into
        placeholder entries that the VisualAgent can work with.

        Args:
            script: The content script.

        Returns:
            List of dicts with at least a ``description`` key.
        """
        items: list[dict] = []
        for sec in script.sections:
            for vs in sec.visual_suggestions:
                items.append({
                    "description": vs,
                    "section_title": sec.title,
                    "media_type": "image",
                })
        # If no visual suggestions exist, create a placeholder
        if not items:
            items.append({
                "description": f"Hero image for: {script.title}",
                "section_title": "cover",
                "media_type": "image",
            })
        return items

    @staticmethod
    def _build_voice_script(script: ContentScript) -> str:
        """Concatenate script sections into a single voiceover string.

        Args:
            script: The content script.

        Returns:
            Plain-text voiceover script.
        """
        parts: list[str] = [script.hook]
        for sec in script.sections:
            parts.append(sec.content)
        parts.append(script.conclusion)
        parts.append(script.call_to_action)
        return "\n\n".join(parts)

    @staticmethod
    def _build_seo_content(
        script: ContentScript,
        visuals: list[VisualAsset],
    ) -> str:
        """Assemble a content string for SEO analysis.

        Args:
            script: The content script.
            visuals: Visual assets (used for alt-text keywords).

        Returns:
            Plain-text content for SEO agent.
        """
        parts: list[str] = [
            f"Title: {script.title}",
            f"Hook: {script.hook}",
        ]
        for sec in script.sections:
            parts.append(f"\n{sec.title}: {sec.content[:500]}")
        parts.append(f"\nConclusion: {script.conclusion}")
        if visuals:
            alt_texts = [v.alt_text for v in visuals if v.alt_text]
            if alt_texts:
                parts.append(f"\nImage alt texts: {', '.join(alt_texts[:5])}")
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Individual stage runners
    # ------------------------------------------------------------------

    async def _stage_research(self, topic: str) -> ResearchTopic:
        """Run the ResearchAgent."""
        return await self.research_agent.run(topic)

    async def _stage_script(
        self,
        research: ResearchTopic,
        content_type: ContentType,
        style: str,
    ) -> ContentScript:
        """Run the ScriptAgent."""
        return await self.script_agent.run(
            research,
            content_type=content_type.value,
            tone=style,
        )

    async def _stage_visual(
        self, script: ContentScript,
    ) -> list[VisualAsset]:
        """Run the VisualAgent on visual suggestions from the script."""
        items = self._extract_visual_items(script)
        return await self.visual_agent.run(items)

    async def _stage_voice(
        self, script: ContentScript,
    ) -> list[VoiceOutput]:
        """Run the VoiceAgent to produce voiceover audio."""
        voice_script = self._build_voice_script(script)
        return await self.voice_agent.run(voice_script)

    async def _stage_seo(
        self,
        script: ContentScript,
        visuals: list[VisualAsset],
    ) -> SEOResult:
        """Run the SEOAgent."""
        content = self._build_seo_content(script, visuals)
        return await self.seo_agent.run(content)

    async def _stage_quality(
        self, package: ContentPackage,
    ) -> QualityReport:
        """Run the QualityAgent."""
        return await self.quality_agent.run(package)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run_pipeline(
        self,
        topic: str,
        content_type: ContentType = ContentType.ARTICLE,
        style: str = "professional",
    ) -> ContentPackage:
        """Execute the full content pipeline for *topic*.

        Stages are executed in dependency order:

        1. **Research** — gather facts and context.
        2. **Script** — write the content script.
        3. **Visual + Voice** *(parallel)* — generate visual suggestions
           and voice-over audio simultaneously.
        4. **SEO** — optimise metadata and keywords.
        5. **Quality** — assess overall quality and approve/reject.

        Each stage is retried up to ``MAX_STAGE_RETRIES`` times on failure.
        Non-critical stages (Visual, Voice, SEO) are skipped gracefully
        when they ultimately fail; critical failures (Research, Script)
        abort the pipeline early.

        Args:
            topic: The content topic / subject.
            content_type: Desired content format.
            style: Tone style string (maps to ``ToneStyle``).

        Returns:
            A ``ContentPackage`` (possibly partially populated on failure).
        """
        logger.info(
            "Pipeline started: topic='%s' type=%s style=%s",
            topic,
            content_type.value,
            style,
        )
        pipeline_start = time.time()
        self.tracker.start_pipeline(topic)

        package = ContentPackage(topic=topic, content_type=content_type)

        # ---- Stage 1: Research (critical) ----
        research = await self._run_with_retry(
            "Research",
            lambda: self._stage_research(topic),
            critical=True,
        )
        if research is None:
            # Should not happen when critical=True, but guard anyway
            logger.error("Research returned None unexpectedly")
            self.tracker.finish_pipeline()
            return package

        package.research = research
        logger.info(
            "Research complete: %d key facts, %d sources",
            len(research.key_facts),
            len(research.sources),
        )

        # ---- Stage 2: Script (critical) ----
        script = await self._run_with_retry(
            "Script",
            lambda: self._stage_script(research, content_type, style),
            critical=True,
        )
        if script is None:
            logger.error("Script returned None unexpectedly")
            self.tracker.finish_pipeline()
            return package

        package.script = script
        logger.info("Script complete: %d words", script.word_count)

        # ---- Stages 3 & 4: Visual + Voice (parallel, non-critical) ----
        visual_task = asyncio.create_task(
            self._run_with_retry(
                "Visual",
                lambda: self._stage_visual(script),
                critical=False,
            )
        )
        voice_task = asyncio.create_task(
            self._run_with_retry(
                "Voice",
                lambda: self._stage_voice(script),
                critical=False,
            )
        )

        visual_result, voice_result = await asyncio.gather(
            visual_task, voice_task,
        )

        if visual_result is not None:
            package.visuals = visual_result
            logger.info("Visual complete: %d assets", len(visual_result))
        else:
            package.visuals = []
            logger.warning("Visual stage skipped")

        if voice_result is not None:
            package.voice_outputs = voice_result
            logger.info("Voice complete: %d outputs", len(voice_result))
        else:
            package.voice_outputs = []
            logger.warning("Voice stage skipped")

        # ---- Stage 5: SEO (non-critical) ----
        seo = await self._run_with_retry(
            "SEO",
            lambda: self._stage_seo(script, package.visuals),
            critical=False,
        )
        if seo is not None:
            package.seo = seo
            logger.info("SEO complete: score=%.2f", seo.seo_score)
        else:
            logger.warning("SEO stage skipped")

        # ---- Stage 6: Quality (non-critical) ----
        quality = await self._run_with_retry(
            "Quality",
            lambda: self._stage_quality(package),
            critical=False,
        )
        if quality is not None:
            package.quality = quality
            logger.info(
                "Quality complete: overall=%.2f approved=%s",
                quality.overall_score,
                quality.approved,
            )
        else:
            logger.warning("Quality stage skipped")

        # ---- Finalise ----
        elapsed = time.time() - pipeline_start
        logger.info("Pipeline finished in %.1fs", elapsed)

        pipeline_metrics = self.tracker.finish_pipeline()
        package.total_tokens_used = pipeline_metrics.total_tokens
        package.total_api_calls = pipeline_metrics.total_api_calls
        package.total_cost_usd = pipeline_metrics.total_cost_usd

        # Persist analytics report
        self.tracker.save_report()
        logger.info("Analytics summary: %s", self.tracker.summary())

        return package

    def run(
        self,
        topic: str,
        content_type: ContentType = ContentType.ARTICLE,
        style: str = "professional",
    ) -> ContentPackage:
        """Synchronous wrapper around :meth:`run_pipeline`.

        Convenience method for callers that are not already inside an
        ``async`` context.

        Args:
            topic: The content topic / subject.
            content_type: Desired content format.
            style: Tone style string.

        Returns:
            A fully populated ``ContentPackage``.
        """
        return asyncio.run(
            self.run_pipeline(topic, content_type, style)
        )

    def export_package(
        self,
        package: ContentPackage,
        filename: Optional[str] = None,
    ) -> str:
        """Persist a ContentPackage to disk as JSON.

        Args:
            package: The content package to export.
            filename: Output filename.  Auto-generated from topic and
                timestamp when not provided.

        Returns:
            Absolute path to the exported JSON file.
        """
        output_dir = Path(self.config.pipeline.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if not filename:
            safe_topic = package.topic.replace(" ", "_")[:50]
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"content_{safe_topic}_{ts}.json"

        path = output_dir / filename
        path.write_text(package.model_dump_json(indent=2))
        logger.info("ContentPackage exported to %s", path)
        return str(path.resolve())

"""Tests for PipelineOrchestrator end-to-end with mocked agents."""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

from src.models.schemas import (
    ContentPackage,
    ContentScript,
    ContentType,
    PipelineMetrics,
    QualityReport,
    ResearchTopic,
    SEOResult,
    VisualAsset,
    VoiceOutput,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_mock_config():
    cfg = MagicMock()
    cfg.mimo = MagicMock()
    cfg.mimo.api_key = "test-key"
    cfg.mimo.base_url = "https://test.api/v1"
    cfg.mimo.model_pro = "mimo-v2.5-pro"
    cfg.mimo.model_omni = "mimo-v2.5"
    cfg.mimo.model_tts = "mimo-v2.5-tts"
    cfg.mimo.temperature = 0.7
    cfg.mimo.top_p = 0.95
    cfg.mimo.max_completion_tokens = 4096
    cfg.mimo.max_retries = 2
    cfg.mimo.request_timeout = 30
    cfg.pipeline = MagicMock()
    cfg.pipeline.output_dir = "/tmp/test_pipeline_output"
    cfg.pipeline.min_quality_score = 0.7
    cfg.pipeline.max_concurrent_agents = 2
    cfg.pipeline.log_level = "DEBUG"
    cfg.pipeline.enable_analytics = True
    cfg.default_model = "mimo-v2.5-pro"
    cfg.default_temperature = 0.7
    cfg.default_max_tokens = 4096
    cfg.research_max_queries = 3
    cfg.research_model = "mimo-v2.5-pro"
    cfg.research_max_tokens = 4096
    cfg.script_default_tone = "professional"
    cfg.script_default_style = "informative"
    cfg.script_model = "mimo-v2.5-pro"
    cfg.script_temperature = 0.7
    cfg.script_max_tokens = 8192
    cfg.models = {"pro": "mimo-v2.5-pro", "omni": "mimo-v2.5"}
    return cfg


def _sample_research():
    return ResearchTopic(
        topic="Test Topic",
        summary="A comprehensive summary of the test topic.",
        key_facts=["Fact 1", "Fact 2"],
        subtopics=["sub1"],
        trends=["trend1"],
        sources=["https://example.com"],
    )


def _sample_script():
    return ContentScript(
        title="Test Script Title",
        hook="An engaging hook!",
        sections=[
            MagicMock(
                title="Section 1",
                content="Content of section 1.",
                duration_seconds=60,
                visual_suggestions=["Image of a robot"],
                speaker_notes=None,
                voice_direction=None,
            ),
        ],
        conclusion="In conclusion, this is great.",
        call_to_action="Subscribe!",
        estimated_duration_seconds=120,
        word_count=200,
    )


def _sample_visuals():
    return [
        VisualAsset(
            asset_type="image",
            description="A robot image",
            suggested_use="Hero image",
            quality_score=0.9,
            alt_text="Robot assistant",
            tags=["ai", "robot"],
        )
    ]


def _sample_voice():
    return [
        VoiceOutput(
            audio_path="/tmp/test.mp3",
            duration_seconds=10.0,
            transcript="An engaging hook! Content of section 1.",
            voice_config=MagicMock(),
            file_size_bytes=160000,
        )
    ]


def _sample_seo():
    return SEOResult(
        title="Test Topic Guide",
        meta_description="A guide about the test topic.",
        keywords=["test", "topic"],
        tags=["test"],
        hashtags=["#test"],
        readability_score=0.8,
        seo_score=0.85,
        suggestions=["Add more links"],
    )


def _sample_quality():
    return QualityReport(
        overall_score=0.88,
        accuracy_score=0.9,
        engagement_score=0.85,
        clarity_score=0.9,
        originality_score=0.8,
        feedback=["Excellent structure"],
        suggestions=["Add statistics"],
        approved=True,
    )


def _mock_tracker():
    """Create a mock AnalyticsTracker."""
    tracker = MagicMock()
    tracker.start_pipeline = MagicMock()
    tracker.finish_pipeline = MagicMock(return_value=PipelineMetrics(
        topic="Test Topic",
        total_tokens=5000,
        total_api_calls=6,
        total_cost_usd=0.01,
        total_duration_seconds=12.5,
    ))
    tracker.save_report = MagicMock()
    tracker.summary = MagicMock(return_value={"topic": "Test Topic", "total_tokens": 5000})
    return tracker


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestPipelineOrchestrator:
    """Test PipelineOrchestrator end-to-end with mocked agents."""

    @pytest.mark.asyncio
    async def test_full_pipeline_success(self):
        """All stages succeed → fully populated ContentPackage."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        cfg = _make_mock_config()
        tracker = _mock_tracker()

        with patch("src.pipeline.orchestrator.ResearchAgent"), \
             patch("src.pipeline.orchestrator.ScriptAgent"), \
             patch("src.pipeline.orchestrator.VisualAgent"), \
             patch("src.pipeline.orchestrator.VoiceAgent"), \
             patch("src.pipeline.orchestrator.SEOAgent"), \
             patch("src.pipeline.orchestrator.QualityAgent"):

            orch = PipelineOrchestrator(config=cfg, tracker=tracker)

            orch.research_agent = MagicMock()
            orch.research_agent.run = AsyncMock(return_value=_sample_research())

            orch.script_agent = MagicMock()
            orch.script_agent.run = AsyncMock(return_value=_sample_script())

            orch.visual_agent = MagicMock()
            orch.visual_agent.run = AsyncMock(return_value=_sample_visuals())

            orch.voice_agent = MagicMock()
            orch.voice_agent.run = AsyncMock(return_value=_sample_voice())

            orch.seo_agent = MagicMock()
            orch.seo_agent.run = AsyncMock(return_value=_sample_seo())

            orch.quality_agent = MagicMock()
            orch.quality_agent.run = AsyncMock(return_value=_sample_quality())

            result = await orch.run_pipeline("Test Topic")

            assert isinstance(result, ContentPackage)
            assert result.topic == "Test Topic"
            assert result.research is not None
            assert result.script is not None
            assert result.seo is not None
            assert result.quality is not None

    @pytest.mark.asyncio
    async def test_research_failure_aborts_pipeline(self):
        """Research is critical — failure should abort the pipeline."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        cfg = _make_mock_config()
        tracker = _mock_tracker()

        with patch("src.pipeline.orchestrator.ResearchAgent"), \
             patch("src.pipeline.orchestrator.ScriptAgent"), \
             patch("src.pipeline.orchestrator.VisualAgent"), \
             patch("src.pipeline.orchestrator.VoiceAgent"), \
             patch("src.pipeline.orchestrator.SEOAgent"), \
             patch("src.pipeline.orchestrator.QualityAgent"):

            orch = PipelineOrchestrator(config=cfg, tracker=tracker)
            orch.research_agent = MagicMock()
            orch.research_agent.run = AsyncMock(side_effect=Exception("Research API down"))

            with pytest.raises(RuntimeError, match="Research failed"):
                await orch.run_pipeline("Test Topic")

    @pytest.mark.asyncio
    async def test_visual_failure_is_skipped(self):
        """Visual stage is non-critical — failure should be skipped gracefully."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        cfg = _make_mock_config()
        tracker = _mock_tracker()

        with patch("src.pipeline.orchestrator.ResearchAgent"), \
             patch("src.pipeline.orchestrator.ScriptAgent"), \
             patch("src.pipeline.orchestrator.VisualAgent"), \
             patch("src.pipeline.orchestrator.VoiceAgent"), \
             patch("src.pipeline.orchestrator.SEOAgent"), \
             patch("src.pipeline.orchestrator.QualityAgent"):

            orch = PipelineOrchestrator(config=cfg, tracker=tracker)
            orch.research_agent = MagicMock()
            orch.research_agent.run = AsyncMock(return_value=_sample_research())
            orch.script_agent = MagicMock()
            orch.script_agent.run = AsyncMock(return_value=_sample_script())
            orch.visual_agent = MagicMock()
            orch.visual_agent.run = AsyncMock(side_effect=Exception("Vision API down"))
            orch.voice_agent = MagicMock()
            orch.voice_agent.run = AsyncMock(return_value=_sample_voice())
            orch.seo_agent = MagicMock()
            orch.seo_agent.run = AsyncMock(return_value=_sample_seo())
            orch.quality_agent = MagicMock()
            orch.quality_agent.run = AsyncMock(return_value=_sample_quality())

            result = await orch.run_pipeline("Test Topic")

            assert result.visuals == []  # skipped
            assert result.script is not None  # other stages succeeded

    @pytest.mark.asyncio
    async def test_voice_and_seo_failures_skipped(self):
        """Voice and SEO are non-critical — both failing should still complete."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        cfg = _make_mock_config()
        tracker = _mock_tracker()

        with patch("src.pipeline.orchestrator.ResearchAgent"), \
             patch("src.pipeline.orchestrator.ScriptAgent"), \
             patch("src.pipeline.orchestrator.VisualAgent"), \
             patch("src.pipeline.orchestrator.VoiceAgent"), \
             patch("src.pipeline.orchestrator.SEOAgent"), \
             patch("src.pipeline.orchestrator.QualityAgent"):

            orch = PipelineOrchestrator(config=cfg, tracker=tracker)
            orch.research_agent = MagicMock()
            orch.research_agent.run = AsyncMock(return_value=_sample_research())
            orch.script_agent = MagicMock()
            orch.script_agent.run = AsyncMock(return_value=_sample_script())
            orch.visual_agent = MagicMock()
            orch.visual_agent.run = AsyncMock(return_value=_sample_visuals())
            orch.voice_agent = MagicMock()
            orch.voice_agent.run = AsyncMock(side_effect=Exception("TTS down"))
            orch.seo_agent = MagicMock()
            orch.seo_agent.run = AsyncMock(side_effect=Exception("SEO down"))
            orch.quality_agent = MagicMock()
            orch.quality_agent.run = AsyncMock(return_value=_sample_quality())

            result = await orch.run_pipeline("Test Topic")

            assert result.voice_outputs == []
            assert result.seo is None
            assert result.quality is not None

    @pytest.mark.asyncio
    async def test_extract_visual_items_with_suggestions(self):
        """_extract_visual_items should build items from section visual_suggestions."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        script = _sample_script()
        items = PipelineOrchestrator._extract_visual_items(script)

        assert len(items) >= 1
        assert items[0]["description"] == "Image of a robot"

    @pytest.mark.asyncio
    async def test_extract_visual_items_no_suggestions(self):
        """_extract_visual_items should create a placeholder when no suggestions exist."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        script = ContentScript(
            title="Empty Script",
            hook="Hook",
            sections=[
                MagicMock(title="S1", content="C1", visual_suggestions=[]),
            ],
            conclusion="End",
            call_to_action="CTA",
        )

        items = PipelineOrchestrator._extract_visual_items(script)
        assert len(items) == 1
        assert "Empty Script" in items[0]["description"]

    @pytest.mark.asyncio
    async def test_build_voice_script(self):
        """_build_voice_script should concatenate hook + sections + conclusion + CTA."""
        from src.pipeline.orchestrator import PipelineOrchestrator

        script = _sample_script()
        voice_text = PipelineOrchestrator._build_voice_script(script)

        assert "engaging hook" in voice_text
        assert "Content of section 1" in voice_text
        assert "Subscribe" in voice_text

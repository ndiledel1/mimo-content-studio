"""Tests for agent run() methods, error handling, and retry logic."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.models.schemas import (
    ContentPackage,
    ContentType,
    ResearchTopic,
    ScriptSection,
    ContentScript,
    QualityReport,
    SEOResult,
    VisualAsset,
    VoiceOutput,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_mock_config():
    """Build a MagicMock config with all attributes agents expect."""
    cfg = MagicMock()
    cfg.api_key = "test-key"
    cfg.base_url = "https://test.api/v1"

    # MiMoConfig attributes
    cfg.mimo = MagicMock()
    cfg.mimo.api_key = "test-key"
    cfg.mimo.base_url = "https://test.api/v1"
    cfg.mimo.model_pro = "mimo-v2.5-pro"
    cfg.mimo.model_omni = "mimo-v2.5"
    cfg.mimo.model_flash = "mimo-v2-flash"
    cfg.mimo.model_tts = "mimo-v2.5-tts"
    cfg.mimo.temperature = 0.7
    cfg.mimo.top_p = 0.95
    cfg.mimo.max_completion_tokens = 4096
    cfg.mimo.max_retries = 2
    cfg.mimo.request_timeout = 30

    # PipelineConfig attributes
    cfg.pipeline = MagicMock()
    cfg.pipeline.output_dir = "/tmp/test_output"
    cfg.pipeline.min_quality_score = 0.7

    # Agent-specific config attributes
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


def _make_api_response(content_str: str, prompt_tokens=100, completion_tokens=200):
    """Build a mock API response dict."""
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": content_str,
                    "tool_calls": None,
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


# ---------------------------------------------------------------------------
# ResearchAgent
# ---------------------------------------------------------------------------

class TestResearchAgent:
    """Test ResearchAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_research_topic(self):
        """Successful API call should return a ResearchTopic."""
        from src.agents.research import ResearchAgent

        cfg = _make_mock_config()
        agent = ResearchAgent(cfg)

        research_data = {
            "summary": "AI healthcare is growing rapidly.",
            "key_findings": ["Finding 1", "Finding 2"],
            "themes": ["innovation"],
            "statistics": ["90% accuracy"],
            "expert_opinions": ["Dr. Smith says..."],
            "sources": [
                {"title": "Source A", "url": "https://a.com", "credibility": "high", "key_point": "Main"}
            ],
            "knowledge_gaps": [],
        }
        agent._call_mimo = AsyncMock(return_value=_make_api_response(json.dumps(research_data)))

        result = await agent.run("AI in healthcare")

        assert result is not None
        assert result.topic == "AI in healthcare"
        assert "growing rapidly" in result.summary

    @pytest.mark.asyncio
    async def test_run_empty_topic_raises(self):
        """An empty topic should raise ValueError."""
        from src.agents.research import ResearchAgent

        cfg = _make_mock_config()
        agent = ResearchAgent(cfg)
        with pytest.raises(ValueError, match="cannot be empty"):
            await agent.run("")

    @pytest.mark.asyncio
    async def test_run_api_failure_raises(self):
        """API exceptions should propagate."""
        from src.agents.research import ResearchAgent

        cfg = _make_mock_config()
        agent = ResearchAgent(cfg)
        agent._call_mimo = AsyncMock(side_effect=RuntimeError("API timeout"))

        with pytest.raises(RuntimeError, match="API timeout"):
            await agent.run("Some topic")

    @pytest.mark.asyncio
    async def test_run_malformed_json_fallback(self):
        """If the model returns non-JSON, agent should still produce a result."""
        from src.agents.research import ResearchAgent

        cfg = _make_mock_config()
        agent = ResearchAgent(cfg)
        agent._call_mimo = AsyncMock(
            return_value=_make_api_response("This is plain text research, not JSON.")
        )

        result = await agent.run("Quantum computing")
        assert result.topic == "Quantum computing"
        assert result.summary  # fallback should still populate summary


# ---------------------------------------------------------------------------
# ScriptAgent
# ---------------------------------------------------------------------------

class TestScriptAgent:
    """Test ScriptAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_content_script(self):
        """Successful API call should return a ContentScript."""
        from src.agents.script import ScriptAgent

        cfg = _make_mock_config()
        agent = ScriptAgent(cfg)

        research = ResearchTopic(
            topic="AI Ethics",
            summary="Ethical considerations in AI development.",
            key_facts=["Fact 1"],
            sources=[],
        )

        script_data = {
            "title": "Understanding AI Ethics",
            "subtitle": "A Deep Dive",
            "introduction": "AI ethics is crucial.",
            "sections": [
                {
                    "heading": "Why Ethics Matter",
                    "content": "Ethics in AI prevents harm.",
                    "key_points": ["Prevent bias"],
                    "section_type": "body",
                }
            ],
            "conclusion": "Ethics must be central.",
            "key_takeaways": ["Always audit AI systems"],
            "seo_keywords": ["AI ethics"],
            "metadata": {},
        }
        agent._call_mimo = AsyncMock(return_value=_make_api_response(json.dumps(script_data)))

        result = await agent.run(research, content_type="blog_post")

        assert result is not None
        assert result.title == "Understanding AI Ethics"

    @pytest.mark.asyncio
    async def test_run_empty_summary_raises(self):
        """Research with no summary should raise ValueError."""
        from src.agents.script import ScriptAgent

        cfg = _make_mock_config()
        agent = ScriptAgent(cfg)

        research = ResearchTopic(topic="Empty", summary="")
        with pytest.raises(ValueError, match="summary"):
            await agent.run(research)

    @pytest.mark.asyncio
    async def test_run_api_error_propagates(self):
        """API errors should propagate from ScriptAgent."""
        from src.agents.script import ScriptAgent

        cfg = _make_mock_config()
        agent = ScriptAgent(cfg)
        research = ResearchTopic(topic="T", summary="Something about the topic.")

        agent._call_mimo = AsyncMock(side_effect=ConnectionError("Network down"))

        with pytest.raises(ConnectionError):
            await agent.run(research)

    @pytest.mark.asyncio
    async def test_run_with_custom_tone(self):
        """Custom tone/style should be passed through."""
        from src.agents.script import ScriptAgent

        cfg = _make_mock_config()
        agent = ScriptAgent(cfg)
        research = ResearchTopic(topic="T", summary="S", key_facts=[], sources=[])

        script_data = {
            "title": "Casual Title",
            "hook": "Hey!",
            "sections": [{"heading": "H", "content": "C", "key_points": [], "section_type": "body"}],
            "conclusion": "Done",
            "call_to_action": "Like",
            "metadata": {},
        }
        agent._call_mimo = AsyncMock(return_value=_make_api_response(json.dumps(script_data)))

        result = await agent.run(research, tone="casual", style="entertaining")
        assert result is not None


# ---------------------------------------------------------------------------
# QualityAgent
# ---------------------------------------------------------------------------

class TestQualityAgent:
    """Test QualityAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_quality_report(self):
        """Successful call should return a QualityReport."""
        from src.agents.quality import QualityAgent

        cfg = _make_mock_config()
        agent = QualityAgent(cfg)

        package = ContentPackage(topic="Test", content_type=ContentType.ARTICLE)

        report_json = json.dumps({
            "overall_score": 0.85,
            "accuracy_score": 0.9,
            "engagement_score": 0.8,
            "clarity_score": 0.85,
            "originality_score": 0.75,
            "feedback": ["Well structured"],
            "suggestions": ["Add more data"],
            "approved": True,
        })
        agent.client.chat = AsyncMock(return_value=report_json)

        result = await agent.run(package)

        assert isinstance(result, QualityReport)
        assert result.overall_score == 0.85
        assert result.approved is True

    @pytest.mark.asyncio
    async def test_run_unparseable_json_returns_defaults(self):
        """If the model returns garbage, a default report should be produced."""
        from src.agents.quality import QualityAgent

        cfg = _make_mock_config()
        agent = QualityAgent(cfg)

        package = ContentPackage(topic="Test", content_type=ContentType.ARTICLE)
        agent.client.chat = AsyncMock(return_value="NOT VALID JSON AT ALL")

        result = await agent.run(package)

        assert isinstance(result, QualityReport)
        assert result.overall_score == 0.5  # default fallback
        assert result.approved is False

    @pytest.mark.asyncio
    async def test_run_api_failure_propagates(self):
        """API errors should propagate."""
        from src.agents.quality import QualityAgent

        cfg = _make_mock_config()
        agent = QualityAgent(cfg)
        package = ContentPackage(topic="Test", content_type=ContentType.ARTICLE)
        agent.client.chat = AsyncMock(side_effect=Exception("Rate limited"))

        with pytest.raises(Exception, match="Rate limited"):
            await agent.run(package)

    @pytest.mark.asyncio
    async def test_parse_report_score_clamping(self):
        """Scores outside [0,1] should be clamped by _parse_report."""
        from src.agents.quality import QualityAgent

        cfg = _make_mock_config()
        agent = QualityAgent(cfg)

        raw = json.dumps({
            "overall_score": 1.5,
            "accuracy_score": -0.3,
            "engagement_score": 0.8,
            "clarity_score": 0.7,
            "originality_score": 0.6,
            "feedback": [],
            "suggestions": [],
            "approved": False,
        })

        report = agent._parse_report(raw)
        assert report.overall_score == 1.0  # clamped
        assert report.accuracy_score == 0.0  # clamped


# ---------------------------------------------------------------------------
# SEOAgent
# ---------------------------------------------------------------------------

class TestSEOAgent:
    """Test SEOAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_seo_result(self):
        """Successful call should return an SEOResult."""
        from src.agents.seo import SEOAgent

        cfg = _make_mock_config()
        agent = SEOAgent(cfg)

        seo_json = json.dumps({
            "primary_keywords": ["AI healthcare"],
            "secondary_keywords": ["medical AI", "health tech"],
            "tags": ["ai", "healthcare"],
            "hashtags": ["#AIHealth"],
            "meta_description": "Learn about AI in healthcare.",
            "title_suggestions": ["AI Healthcare Guide"],
            "og_description": "AI healthcare overview",
            "twitter_description": "AI in healthcare",
            "search_intent": "informational",
        })
        agent.client.chat = AsyncMock(return_value=seo_json)

        result = await agent.run("Content about AI in healthcare")

        assert isinstance(result, SEOResult)
        assert "AI healthcare" in result.primary_keywords

    @pytest.mark.asyncio
    async def test_run_unparseable_returns_empty(self):
        """Bad JSON should return an SEOResult with empty fields."""
        from src.agents.seo import SEOAgent

        cfg = _make_mock_config()
        agent = SEOAgent(cfg)
        agent.client.chat = AsyncMock(return_value="garbage response")

        result = await agent.run("Some content")

        assert isinstance(result, SEOResult)
        assert result.primary_keywords == []


# ---------------------------------------------------------------------------
# VisualAgent
# ---------------------------------------------------------------------------

class TestVisualAgent:
    """Test VisualAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_visual_assets(self):
        """Successful call should return a list of VisualAsset-like objects."""
        from src.agents.visual import VisualAgent

        cfg = _make_mock_config()
        agent = VisualAgent(cfg)

        analysis_json = json.dumps({
            "description": "A modern hospital interior",
            "dominant_colors": ["#FFFFFF", "#00AAFF"],
            "detected_objects": ["hospital bed", "monitor"],
            "mood": "clinical",
            "suggested_alt_text": "Modern hospital room",
            "style_tags": ["minimalist"],
        })
        agent.client.chat = AsyncMock(return_value=analysis_json)

        items = [{"url": "https://example.com/img.png", "media_type": "image"}]
        results = await agent.run(items)

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_run_api_failure_produces_error_asset(self):
        """Failed analysis should produce an error-placeholder asset."""
        from src.agents.visual import VisualAgent

        cfg = _make_mock_config()
        agent = VisualAgent(cfg)
        agent.client.chat = AsyncMock(side_effect=Exception("Vision model error"))

        items = [{"url": "https://example.com/broken.png"}]
        results = await agent.run(items)

        assert len(results) == 1
        assert "analysis failed" in results[0].description.lower() or "failed" in results[0].description.lower()

    @pytest.mark.asyncio
    async def test_run_multiple_items(self):
        """Multiple items should produce multiple results."""
        from src.agents.visual import VisualAgent

        cfg = _make_mock_config()
        agent = VisualAgent(cfg)
        agent.client.chat = AsyncMock(return_value=json.dumps({
            "description": "test",
            "dominant_colors": [],
            "detected_objects": [],
            "mood": "neutral",
            "suggested_alt_text": "test image",
            "style_tags": [],
        }))

        items = [
            {"url": "https://example.com/1.png"},
            {"url": "https://example.com/2.png"},
        ]
        results = await agent.run(items)
        assert len(results) == 2


# ---------------------------------------------------------------------------
# VoiceAgent
# ---------------------------------------------------------------------------

class TestVoiceAgent:
    """Test VoiceAgent.run() with mocked API calls."""

    @pytest.mark.asyncio
    async def test_run_returns_voice_outputs(self):
        """Successful call should return VoiceOutput objects."""
        from src.agents.voice import VoiceAgent

        cfg = _make_mock_config()
        agent = VoiceAgent(cfg)

        segments_json = json.dumps([
            {"text": "Welcome to the show.", "emotion": "warm", "pause_after_ms": 500},
            {"text": "Let's get started.", "emotion": "excited", "pause_after_ms": 0},
        ])
        agent.client.chat = AsyncMock(return_value=segments_json)
        agent.client.tts = AsyncMock(return_value={
            "audio_b64": "UklGRiQAAABXQVZFZm10",
            "duration_seconds": 3.5,
        })

        results = await agent.run("Welcome to the show. Let's get started.")

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_run_empty_script_uses_single_segment(self):
        """If segmentation fails, the full script becomes one segment."""
        from src.agents.voice import VoiceAgent

        cfg = _make_mock_config()
        agent = VoiceAgent(cfg)

        agent.client.chat = AsyncMock(return_value="NOT JSON")
        agent.client.tts = AsyncMock(return_value={
            "audio_b64": "base64data",
            "duration_seconds": 10.0,
        })

        results = await agent.run("A short script.")
        assert len(results) == 1

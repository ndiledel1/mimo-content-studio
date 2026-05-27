"""Tests for Pydantic schema validation and serialization."""

import pytest
from datetime import datetime
from pydantic import ValidationError

from src.models.schemas import (
    AgentMetrics,
    ContentPackage,
    ContentScript,
    ContentType,
    PipelineMetrics,
    QualityReport,
    ResearchTopic,
    ScriptSection,
    SEOResult,
    ToneStyle,
    VisualAsset,
    VoiceConfig,
    VoiceOutput,
)


# ──────────────────────────────────────────────────────────────────────
# ResearchTopic
# ──────────────────────────────────────────────────────────────────────

class TestResearchTopic:
    """Validate ResearchTopic schema."""

    def test_defaults(self):
        """All optional fields should have sensible defaults."""
        rt = ResearchTopic(topic="test")
        assert rt.topic == "test"
        assert rt.subtopics == []
        assert rt.key_facts == []
        assert rt.summary == ""
        assert rt.confidence_score == 0.0

    def test_full_construction(self, sample_research_topic):
        """A fully-populated instance should round-trip via JSON."""
        data = sample_research_topic.model_dump()
        restored = ResearchTopic(**data)
        assert restored.topic == sample_research_topic.topic
        assert len(restored.key_facts) == len(sample_research_topic.key_facts)
        assert restored.confidence_score == sample_research_topic.confidence_score

    def test_confidence_score_boundary(self):
        """confidence_score must be between 0.0 and 1.0."""
        ResearchTopic(topic="t", confidence_score=0.0)
        ResearchTopic(topic="t", confidence_score=1.0)
        with pytest.raises(ValidationError):
            ResearchTopic(topic="t", confidence_score=1.1)
        with pytest.raises(ValidationError):
            ResearchTopic(topic="t", confidence_score=-0.1)

    def test_empty_topic_is_allowed(self):
        """An empty topic string should still be valid at schema level."""
        rt = ResearchTopic(topic="")
        assert rt.topic == ""


# ──────────────────────────────────────────────────────────────────────
# ContentScript
# ──────────────────────────────────────────────────────────────────────

class TestContentScript:
    """Validate ContentScript schema."""

    def test_minimal_construction(self):
        """Required fields only should work with sensible defaults."""
        cs = ContentScript(
            title="Test",
            hook="Hook text",
            sections=[],
            conclusion="End",
            call_to_action="CTA",
        )
        assert cs.tone == ToneStyle.PROFESSIONAL
        assert cs.content_type == ContentType.ARTICLE
        assert cs.metadata == {}
        assert cs.word_count == 0

    def test_with_sections(self, sample_content_script):
        """Script with sections should serialize correctly."""
        data = sample_content_script.model_dump()
        assert len(data["sections"]) == 3
        restored = ContentScript(**data)
        assert restored.title == sample_content_script.title
        assert len(restored.sections) == 3

    def test_section_visual_suggestions_default(self):
        """ScriptSection.visual_suggestions defaults to empty list."""
        sec = ScriptSection(title="S", content="C")
        assert sec.visual_suggestions == []
        assert sec.duration_seconds is None

    def test_json_roundtrip(self, sample_content_script):
        """Full JSON serialization and deserialization should preserve data."""
        json_str = sample_content_script.model_dump_json()
        restored = ContentScript.model_validate_json(json_str)
        assert restored.title == sample_content_script.title
        assert restored.hook == sample_content_script.hook
        assert len(restored.sections) == len(sample_content_script.sections)


# ──────────────────────────────────────────────────────────────────────
# QualityReport
# ──────────────────────────────────────────────────────────────────────

class TestQualityReport:
    """Validate QualityReport schema."""

    def test_valid_scores(self):
        """Scores at boundary values 0.0 and 1.0 should be accepted."""
        qr = QualityReport(
            overall_score=0.0,
            accuracy_score=1.0,
            engagement_score=0.5,
            clarity_score=0.5,
            originality_score=0.5,
        )
        assert qr.approved is False  # default

    def test_score_out_of_range_rejected(self):
        """Scores outside [0, 1] must raise ValidationError."""
        with pytest.raises(ValidationError):
            QualityReport(
                overall_score=1.5,
                accuracy_score=0.5,
                engagement_score=0.5,
                clarity_score=0.5,
                originality_score=0.5,
            )

    def test_approved_default_false(self):
        """approved defaults to False."""
        qr = QualityReport(
            overall_score=0.9,
            accuracy_score=0.9,
            engagement_score=0.9,
            clarity_score=0.9,
            originality_score=0.9,
        )
        assert qr.approved is False

    def test_feedback_and_suggestions_defaults(self):
        """feedback and suggestions default to empty lists."""
        qr = QualityReport(
            overall_score=0.5,
            accuracy_score=0.5,
            engagement_score=0.5,
            clarity_score=0.5,
            originality_score=0.5,
        )
        assert qr.feedback == []
        assert qr.suggestions == []


# ──────────────────────────────────────────────────────────────────────
# SEOResult
# ──────────────────────────────────────────────────────────────────────

class TestSEOResult:
    """Validate SEOResult schema."""

    def test_defaults(self):
        """All list fields should default to empty, scores to 0."""
        seo = SEOResult(title="T", meta_description="Desc")
        assert seo.keywords == []
        assert seo.tags == []
        assert seo.seo_score == 0.0

    def test_score_boundary(self):
        """seo_score and readability_score must be in [0, 1]."""
        SEOResult(title="T", meta_description="D", seo_score=0.0, readability_score=1.0)
        with pytest.raises(ValidationError):
            SEOResult(title="T", meta_description="D", seo_score=2.0)

    def test_json_serialization(self, sample_seo_result):
        """SEOResult should serialize to valid JSON."""
        json_str = sample_seo_result.model_dump_json()
        assert "AI healthcare" in json_str
        restored = SEOResult.model_validate_json(json_str)
        assert restored.title == sample_seo_result.title


# ──────────────────────────────────────────────────────────────────────
# ContentPackage
# ──────────────────────────────────────────────────────────────────────

class TestContentPackage:
    """Validate ContentPackage schema."""

    def test_minimal_construction(self):
        """A package with only topic and content_type should work."""
        pkg = ContentPackage(topic="Test", content_type=ContentType.ARTICLE)
        assert pkg.research is None
        assert pkg.script is None
        assert pkg.visuals == []
        assert pkg.total_cost_usd == 0.0

    def test_full_package_roundtrip(self, sample_content_package):
        """A fully-populated package should round-trip through JSON."""
        json_str = sample_content_package.model_dump_json()
        restored = ContentPackage.model_validate_json(json_str)
        assert restored.topic == sample_content_package.topic
        assert restored.research is not None
        assert restored.script is not None
        assert len(restored.visuals) == 1

    def test_content_type_enum(self):
        """ContentType enum values should be accessible."""
        assert ContentType.ARTICLE.value == "article"
        assert ContentType.VIDEO_SCRIPT.value == "video_script"

    def test_tone_style_enum(self):
        """ToneStyle enum values should work."""
        cs = ContentScript(
            title="T", hook="H", sections=[], conclusion="C",
            call_to_action="CTA", tone=ToneStyle.CASUAL,
        )
        assert cs.tone == ToneStyle.CASUAL


# ──────────────────────────────────────────────────────────────────────
# AgentMetrics & PipelineMetrics
# ──────────────────────────────────────────────────────────────────────

class TestMetrics:
    """Validate AgentMetrics and PipelineMetrics."""

    def test_agent_metrics_defaults(self):
        am = AgentMetrics(agent_name="Test", model_used="mimo-v2.5-pro")
        assert am.input_tokens == 0
        assert am.success is True
        assert am.error_message is None

    def test_pipeline_metrics_defaults(self):
        pm = PipelineMetrics(topic="Test")
        assert pm.agents == []
        assert pm.total_tokens == 0
        assert pm.completed_at is None

    def test_pipeline_with_agents(self, sample_agent_metrics):
        pm = PipelineMetrics(topic="Test")
        pm.agents = [sample_agent_metrics]
        pm.total_tokens = sample_agent_metrics.total_tokens
        data = pm.model_dump()
        assert len(data["agents"]) == 1
        assert data["agents"][0]["agent_name"] == "ResearchAgent"


# ──────────────────────────────────────────────────────────────────────
# VoiceConfig & VoiceOutput
# ──────────────────────────────────────────────────────────────────────

class TestVoiceSchemas:
    """Validate VoiceConfig and VoiceOutput."""

    def test_voice_config_defaults(self):
        vc = VoiceConfig()
        assert vc.voice_name == "default"
        assert vc.speed == 1.0
        assert vc.language == "en"

    def test_voice_output_roundtrip(self, sample_voice_output):
        data = sample_voice_output.model_dump()
        restored = VoiceOutput(**data)
        assert restored.audio_path == sample_voice_output.audio_path
        assert restored.duration_seconds == 15.5


# ──────────────────────────────────────────────────────────────────────
# VisualAsset
# ──────────────────────────────────────────────────────────────────────

class TestVisualAsset:
    """Validate VisualAsset schema."""

    def test_defaults(self):
        va = VisualAsset(asset_type="image", description="desc", suggested_use="use")
        assert va.quality_score == 0.0
        assert va.alt_text == ""
        assert va.tags == []

    def test_quality_score_boundary(self):
        VisualAsset(asset_type="image", description="d", suggested_use="u", quality_score=1.0)
        with pytest.raises(ValidationError):
            VisualAsset(asset_type="image", description="d", suggested_use="u", quality_score=1.5)

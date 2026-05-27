"""Shared fixtures for MiMo Content Studio tests."""

import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

import pytest

from src.config import MiMoConfig, PipelineConfig, AppConfig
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


# ---------------------------------------------------------------------------
# Config fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mimo_config() -> MiMoConfig:
    """A MiMoConfig with test-safe defaults."""
    return MiMoConfig(
        api_key="test-api-key-12345",
        base_url="https://test.api.mimo.local/v1",
        model_pro="mimo-v2.5-pro",
        model_omni="mimo-v2.5",
        model_flash="mimo-v2-flash",
        model_tts="mimo-v2.5-tts",
        temperature=0.7,
        max_completion_tokens=4096,
        max_retries=3,
        request_timeout=30,
    )


@pytest.fixture
def pipeline_config() -> PipelineConfig:
    """A PipelineConfig with test-safe defaults."""
    return PipelineConfig(
        max_concurrent_agents=2,
        output_dir="/tmp/mimo_test_output",
        log_level="DEBUG",
        enable_analytics=True,
        default_language="en",
        default_style="professional",
        max_script_length=5000,
        min_quality_score=0.7,
    )


@pytest.fixture
def app_config(mimo_config, pipeline_config) -> AppConfig:
    """A fully-populated AppConfig for testing."""
    return AppConfig(mimo=mimo_config, pipeline=pipeline_config)


# ---------------------------------------------------------------------------
# Schema sample data fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_research_topic() -> ResearchTopic:
    """A sample ResearchTopic for testing."""
    return ResearchTopic(
        topic="AI in Healthcare",
        subtopics=["diagnostics", "drug discovery", "patient monitoring"],
        key_facts=[
            "AI diagnostics accuracy exceeds 90% in radiology",
            "Drug discovery timelines reduced by 40%",
        ],
        trends=["LLM-assisted clinical notes", "AI triage systems"],
        sources=["https://example.com/ai-health", "https://example.com/study"],
        summary="AI is transforming healthcare through improved diagnostics and drug discovery.",
        confidence_score=0.85,
    )


@pytest.fixture
def sample_script_section() -> ScriptSection:
    """A sample ScriptSection."""
    return ScriptSection(
        title="Introduction",
        content="Welcome to our deep dive into AI in healthcare.",
        duration_seconds=60,
        speaker_notes="Speak slowly and clearly",
        visual_suggestions=["Hospital corridor with robotic assistant"],
        voice_direction="Warm and inviting",
    )


@pytest.fixture
def sample_content_script(sample_script_section) -> ContentScript:
    """A sample ContentScript for testing."""
    return ContentScript(
        title="The Future of AI in Healthcare",
        hook="What if your doctor had an AI co-pilot?",
        sections=[
            sample_script_section,
            ScriptSection(
                title="Current Applications",
                content="AI is already being used in radiology and pathology.",
                duration_seconds=120,
            ),
            ScriptSection(
                title="Future Outlook",
                content="The next decade will see AI integrated into every aspect of care.",
                duration_seconds=90,
            ),
        ],
        conclusion="AI will not replace doctors but will empower them.",
        call_to_action="Subscribe for more AI insights!",
        estimated_duration_seconds=270,
        word_count=350,
        tone=ToneStyle.PROFESSIONAL,
        content_type=ContentType.VIDEO_SCRIPT,
        metadata={"research_sources_count": 2},
    )


@pytest.fixture
def sample_visual_asset() -> VisualAsset:
    """A sample VisualAsset."""
    return VisualAsset(
        asset_type="image",
        description="A futuristic hospital with AI screens",
        suggested_use="Thumbnail or hero image",
        quality_score=0.9,
        alt_text="Futuristic hospital with holographic AI displays",
        tags=["healthcare", "AI", "futuristic"],
    )


@pytest.fixture
def sample_voice_output() -> VoiceOutput:
    """A sample VoiceOutput."""
    return VoiceOutput(
        audio_path="/tmp/test_audio.mp3",
        duration_seconds=15.5,
        transcript="Welcome to our deep dive into AI in healthcare.",
        voice_config=VoiceConfig(voice_name="narrator", speed=1.0),
        file_size_bytes=245760,
    )


@pytest.fixture
def sample_seo_result() -> SEOResult:
    """A sample SEOResult."""
    return SEOResult(
        title="AI in Healthcare: The Complete Guide",
        meta_description="Discover how AI is transforming healthcare with improved diagnostics, drug discovery, and patient care.",
        keywords=["AI healthcare", "medical AI", "healthcare technology"],
        tags=["ai", "healthcare", "technology"],
        hashtags=["#AIHealthcare", "#MedTech", "#FutureOfMedicine"],
        readability_score=0.82,
        seo_score=0.88,
        suggestions=["Add more internal links", "Include statistics in the introduction"],
    )


@pytest.fixture
def sample_quality_report() -> QualityReport:
    """A sample QualityReport (approved)."""
    return QualityReport(
        overall_score=0.85,
        accuracy_score=0.9,
        engagement_score=0.8,
        clarity_score=0.85,
        originality_score=0.75,
        feedback=["Well-researched content", "Engaging hook"],
        suggestions=["Add more case studies", "Include expert quotes"],
        approved=True,
    )


@pytest.fixture
def sample_agent_metrics() -> AgentMetrics:
    """A sample AgentMetrics."""
    return AgentMetrics(
        agent_name="ResearchAgent",
        model_used="mimo-v2.5-pro",
        input_tokens=1500,
        output_tokens=2000,
        total_tokens=3500,
        api_calls=1,
        duration_seconds=4.5,
        success=True,
    )


@pytest.fixture
def sample_content_package(
    sample_research_topic,
    sample_content_script,
    sample_visual_asset,
    sample_voice_output,
    sample_seo_result,
    sample_quality_report,
) -> ContentPackage:
    """A fully-populated ContentPackage for testing."""
    return ContentPackage(
        topic="AI in Healthcare",
        content_type=ContentType.VIDEO_SCRIPT,
        research=sample_research_topic,
        script=sample_content_script,
        visuals=[sample_visual_asset],
        voice_outputs=[sample_voice_output],
        seo=sample_seo_result,
        quality=sample_quality_report,
        total_tokens_used=12000,
        total_api_calls=6,
        total_cost_usd=0.015,
    )


# ---------------------------------------------------------------------------
# Mock API response fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_chat_response() -> dict:
    """A mock MiMo chat completion response (dict form)."""
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": '{"summary": "AI is transforming healthcare.", "key_findings": ["Finding 1"], "themes": ["innovation"], "sources": []}',
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 500,
            "completion_tokens": 800,
            "total_tokens": 1300,
        },
        "model": "mimo-v2.5-pro",
    }


@pytest.fixture
def mock_openai_chat_response():
    """A mock OpenAI SDK ChatCompletion-like object."""
    response = MagicMock()
    choice = MagicMock()
    choice.message.content = '{"title": "Test", "hook": "Hook", "sections": [], "conclusion": "End", "call_to_action": "CTA"}'
    choice.message.tool_calls = None
    choice.finish_reason = "stop"
    response.choices = [choice]
    response.usage = MagicMock()
    response.usage.prompt_tokens = 300
    response.usage.completion_tokens = 500
    response.usage.total_tokens = 800
    response.model = "mimo-v2.5-pro"
    return response


@pytest.fixture
def mock_mimo_client():
    """A fully mocked MiMoClient (patch src.utils.mimo_client.MiMoClient)."""
    client = MagicMock()
    client.chat = AsyncMock(return_value='{"result": "ok"}')
    client.chat_completion = AsyncMock(return_value={
        "choices": [{"message": {"content": '{"ok": true}', "tool_calls": None}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300},
    })
    client.tts = AsyncMock(return_value={
        "audio_b64": "UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=",
        "duration_seconds": 5.0,
    })
    client.get_metrics = MagicMock(return_value=AgentMetrics(
        agent_name="TestAgent",
        model_used="mimo-v2.5-pro",
        input_tokens=100,
        output_tokens=200,
        total_tokens=300,
        api_calls=1,
        duration_seconds=1.0,
        success=True,
    ))
    client.reset_metrics = MagicMock()
    client._total_input_tokens = 0
    client._total_output_tokens = 0
    client._total_calls = 0
    return client


# ---------------------------------------------------------------------------
# Event loop fixture for async tests
# ---------------------------------------------------------------------------

@pytest.fixture
def event_loop():
    """Create an event loop for pytest-asyncio tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

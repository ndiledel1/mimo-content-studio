"""Pydantic schemas for data validation and structured output."""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ContentType(str, Enum):
    ARTICLE = "article"
    VIDEO_SCRIPT = "video_script"
    PODCAST_SCRIPT = "podcast_script"
    SOCIAL_MEDIA = "social_media"
    NEWSLETTER = "newsletter"


class ToneStyle(str, Enum):
    PROFESSIONAL = "professional"
    CASUAL = "casual"
    EDUCATIONAL = "educational"
    ENTERTAINING = "entertaining"
    PERSUASIVE = "persuasive"


class ResearchTopic(BaseModel):
    """Research findings for a given topic."""
    topic: str
    subtopics: list[str] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    trends: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    summary: str = ""
    confidence_score: float = Field(ge=0.0, le=1.0, default=0.0)


class ScriptSection(BaseModel):
    """A section of the content script."""
    title: str
    content: str
    duration_seconds: Optional[int] = None
    speaker_notes: Optional[str] = None
    visual_suggestions: list[str] = Field(default_factory=list)
    voice_direction: Optional[str] = None


class ContentScript(BaseModel):
    """Complete content script."""
    title: str
    hook: str
    sections: list[ScriptSection]
    conclusion: str
    call_to_action: str
    estimated_duration_seconds: int = 0
    word_count: int = 0
    tone: ToneStyle = ToneStyle.PROFESSIONAL
    content_type: ContentType = ContentType.ARTICLE
    metadata: dict = Field(default_factory=dict)


class VisualAsset(BaseModel):
    """Visual asset analysis result."""
    asset_type: str  # image, video, screenshot
    description: str
    suggested_use: str
    quality_score: float = Field(ge=0.0, le=1.0, default=0.0)
    alt_text: str = ""
    tags: list[str] = Field(default_factory=list)


class VoiceConfig(BaseModel):
    """Voice synthesis configuration."""
    voice_name: str = "default"
    model: str = "mimo-v2.5-tts"
    speed: float = 1.0
    pitch: float = 1.0
    emotion: str = "neutral"
    language: str = "en"


class VoiceOutput(BaseModel):
    """Voice synthesis output."""
    audio_path: str
    duration_seconds: float
    transcript: str
    voice_config: VoiceConfig
    file_size_bytes: int = 0


class SEOResult(BaseModel):
    """SEO optimization result."""
    title: str
    meta_description: str
    keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    hashtags: list[str] = Field(default_factory=list)
    readability_score: float = Field(ge=0.0, le=1.0, default=0.0)
    seo_score: float = Field(ge=0.0, le=1.0, default=0.0)
    suggestions: list[str] = Field(default_factory=list)


class QualityReport(BaseModel):
    """Quality assessment report."""
    overall_score: float = Field(ge=0.0, le=1.0)
    accuracy_score: float = Field(ge=0.0, le=1.0)
    engagement_score: float = Field(ge=0.0, le=1.0)
    clarity_score: float = Field(ge=0.0, le=1.0)
    originality_score: float = Field(ge=0.0, le=1.0)
    feedback: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    approved: bool = False


class ContentPackage(BaseModel):
    """Complete content package with all assets."""
    topic: str
    content_type: ContentType
    research: Optional[ResearchTopic] = None
    script: Optional[ContentScript] = None
    visuals: list[VisualAsset] = Field(default_factory=list)
    voice_outputs: list[VoiceOutput] = Field(default_factory=list)
    seo: Optional[SEOResult] = None
    quality: Optional[QualityReport] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    total_tokens_used: int = 0
    total_api_calls: int = 0
    total_cost_usd: float = 0.0


class AgentMetrics(BaseModel):
    """Metrics for an individual agent run."""
    agent_name: str
    model_used: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    api_calls: int = 0
    duration_seconds: float = 0.0
    success: bool = True
    error_message: Optional[str] = None
    cost_usd: float = 0.0


class PipelineMetrics(BaseModel):
    """Aggregate metrics for the entire pipeline."""
    topic: str
    agents: list[AgentMetrics] = Field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    total_api_calls: int = 0
    total_duration_seconds: float = 0.0
    total_cost_usd: float = 0.0
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

"""Configuration management for MiMo Content Studio."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class MiMoConfig:
    """MiMo API configuration."""
    api_key: str = field(default_factory=lambda: os.getenv("MIMO_API_KEY", ""))
    base_url: str = field(default_factory=lambda: os.getenv("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1"))
    
    # Model IDs
    model_pro: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_PRO", "mimo-v2.5-pro"))
    model_omni: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_OMNI", "mimo-v2.5"))
    model_flash: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_FLASH", "mimo-v2-flash"))
    model_tts: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_TTS", "mimo-v2.5-tts"))
    model_tts_clone: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_TTS_CLONE", "mimo-v2.5-tts-voiceclone"))
    model_tts_design: str = field(default_factory=lambda: os.getenv("MIMO_MODEL_TTS_DESIGN", "mimo-v2.5-tts-voicedesign"))
    
    # Generation parameters
    temperature: float = float(os.getenv("TEMPERATURE", "1.0"))
    top_p: float = float(os.getenv("TOP_P", "0.95"))
    max_completion_tokens: int = int(os.getenv("MAX_COMPLETION_TOKENS", "4096"))
    
    # Retry settings
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "120"))


@dataclass
class PipelineConfig:
    """Pipeline orchestration configuration."""
    max_concurrent_agents: int = int(os.getenv("MAX_CONCURRENT_AGENTS", "5"))
    output_dir: str = field(default_factory=lambda: os.getenv("OUTPUT_DIR", "./output"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    enable_analytics: bool = field(default_factory=lambda: os.getenv("ENABLE_ANALYTICS", "true").lower() == "true")
    
    # Content settings
    default_language: str = "en"
    default_style: str = "professional"
    max_script_length: int = 5000
    min_quality_score: float = 0.7


@dataclass
class AppConfig:
    """Main application configuration."""
    mimo: MiMoConfig = field(default_factory=MiMoConfig)
    pipeline: PipelineConfig = field(default_factory=PipelineConfig)
    
    def validate(self) -> list[str]:
        """Validate configuration and return list of errors."""
        errors = []
        if not self.mimo.api_key:
            errors.append("MIMO_API_KEY is not set")
        if not self.mimo.base_url:
            errors.append("MIMO_BASE_URL is not set")
        return errors


def load_config() -> AppConfig:
    """Load and validate application configuration."""
    config = AppConfig()
    errors = config.validate()
    if errors:
        import warnings
        warnings.warn(f"Configuration warnings: {', '.join(errors)}")
    return config

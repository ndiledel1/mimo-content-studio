"""Analytics and usage tracking for MiMo Content Studio."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models.schemas import AgentMetrics, PipelineMetrics

logger = logging.getLogger(__name__)

# MiMo V2.5 pricing (USD per million tokens)
PRICING = {
    "mimo-v2.5-pro": {"input": 0.435, "output": 0.87},
    "mimo-v2.5": {"input": 0.14, "output": 0.28},
    "mimo-v2-flash": {"input": 0.10, "output": 0.30},
    "mimo-v2.5-tts": {"input": 0.0, "output": 0.0},
    "mimo-v2.5-tts-voiceclone": {"input": 0.0, "output": 0.0},
    "mimo-v2.5-tts-voicedesign": {"input": 0.0, "output": 0.0},
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate cost in USD for given token counts."""
    prices = PRICING.get(model, PRICING["mimo-v2-flash"])
    input_cost = (input_tokens / 1_000_000) * prices["input"]
    output_cost = (output_tokens / 1_000_000) * prices["output"]
    return round(input_cost + output_cost, 6)


class AnalyticsTracker:
    """Track and persist API usage analytics."""

    def __init__(self, output_dir: str = "./output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.metrics: list[AgentMetrics] = []
        self.pipeline_metrics: Optional[PipelineMetrics] = None

    def record(self, metric: AgentMetrics):
        metric.cost_usd = estimate_cost(
            metric.model_used, metric.input_tokens, metric.output_tokens
        )
        self.metrics.append(metric)
        logger.info(
            "Agent %s: %d tokens, %d calls, %.4f USD",
            metric.agent_name,
            metric.total_tokens,
            metric.api_calls,
            metric.cost_usd,
        )

    def start_pipeline(self, topic: str) -> PipelineMetrics:
        self.pipeline_metrics = PipelineMetrics(topic=topic)
        return self.pipeline_metrics

    def finish_pipeline(self) -> PipelineMetrics:
        if not self.pipeline_metrics:
            raise RuntimeError("Pipeline not started")
        pm = self.pipeline_metrics
        pm.agents = list(self.metrics)
        pm.total_input_tokens = sum(m.input_tokens for m in self.metrics)
        pm.total_output_tokens = sum(m.output_tokens for m in self.metrics)
        pm.total_tokens = pm.total_input_tokens + pm.total_output_tokens
        pm.total_api_calls = sum(m.api_calls for m in self.metrics)
        pm.total_cost_usd = sum(m.cost_usd for m in self.metrics)
        pm.completed_at = datetime.utcnow()
        if pm.started_at:
            pm.total_duration_seconds = (pm.completed_at - pm.started_at).total_seconds()
        return pm

    def save_report(self, filename: Optional[str] = None):
        if not self.pipeline_metrics:
            return
        name = filename or f"report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        path = self.output_dir / name
        path.write_text(self.pipeline_metrics.model_dump_json(indent=2))
        logger.info("Analytics report saved to %s", path)
        return str(path)

    def summary(self) -> dict:
        if not self.pipeline_metrics:
            return {}
        pm = self.pipeline_metrics
        return {
            "topic": pm.topic,
            "total_tokens": pm.total_tokens,
            "total_api_calls": pm.total_api_calls,
            "total_cost_usd": round(pm.total_cost_usd, 4),
            "total_duration_seconds": round(pm.total_duration_seconds, 1),
            "agents": {
                m.agent_name: {
                    "tokens": m.total_tokens,
                    "calls": m.api_calls,
                    "cost_usd": round(m.cost_usd, 4),
                    "success": m.success,
                }
                for m in self.metrics
            },
        }

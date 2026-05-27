"""Tests for AnalyticsTracker metrics recording, cost calculation, and report generation."""

import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock

from src.utils.analytics import AnalyticsTracker, estimate_cost, PRICING
from src.models.schemas import AgentMetrics, PipelineMetrics


# ──────────────────────────────────────────────────────────────────────
# estimate_cost
# ──────────────────────────────────────────────────────────────────────

class TestEstimateCost:
    """Test the estimate_cost helper function."""

    def test_pro_model_cost(self):
        """mimo-v2.5-pro: 1M input @ $0.435 + 1M output @ $0.87 = $1.305."""
        cost = estimate_cost("mimo-v2.5-pro", 1_000_000, 1_000_000)
        assert cost == pytest.approx(1.305, abs=1e-4)

    def test_flash_model_cost(self):
        """mimo-v2-flash pricing."""
        cost = estimate_cost("mimo-v2-flash", 500_000, 500_000)
        expected = (500_000 / 1_000_000) * 0.10 + (500_000 / 1_000_000) * 0.30
        assert cost == pytest.approx(expected, abs=1e-6)

    def test_tts_model_zero_cost(self):
        """TTS models should have zero cost."""
        cost = estimate_cost("mimo-v2.5-tts", 10_000, 10_000)
        assert cost == 0.0

    def test_unknown_model_falls_back_to_flash(self):
        """Unknown model should use flash pricing as fallback."""
        cost = estimate_cost("unknown-model", 1_000_000, 1_000_000)
        expected = estimate_cost("mimo-v2-flash", 1_000_000, 1_000_000)
        assert cost == expected

    def test_zero_tokens_zero_cost(self):
        """Zero tokens should produce zero cost."""
        assert estimate_cost("mimo-v2.5-pro", 0, 0) == 0.0

    def test_only_input_tokens(self):
        """Cost with only input tokens (no output)."""
        cost = estimate_cost("mimo-v2.5", 1_000_000, 0)
        assert cost == pytest.approx(0.14, abs=1e-6)

    def test_only_output_tokens(self):
        """Cost with only output tokens (no input)."""
        cost = estimate_cost("mimo-v2.5", 0, 1_000_000)
        assert cost == pytest.approx(0.28, abs=1e-6)


# ──────────────────────────────────────────────────────────────────────
# AnalyticsTracker
# ──────────────────────────────────────────────────────────────────────

class TestAnalyticsTracker:
    """Test AnalyticsTracker recording, aggregation, and reporting."""

    def test_record_metric(self, tmp_path):
        """Recording a metric should compute cost and store it."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))

        metric = AgentMetrics(
            agent_name="ResearchAgent",
            model_used="mimo-v2.5-pro",
            input_tokens=1000,
            output_tokens=2000,
            total_tokens=3000,
            api_calls=1,
            duration_seconds=3.0,
            success=True,
        )
        tracker.record(metric)

        assert len(tracker.metrics) == 1
        assert tracker.metrics[0].cost_usd > 0

    def test_record_multiple_metrics(self, tmp_path):
        """Recording multiple metrics should accumulate."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))

        for i in range(3):
            tracker.record(AgentMetrics(
                agent_name=f"Agent{i}",
                model_used="mimo-v2.5-pro",
                input_tokens=500,
                output_tokens=500,
                total_tokens=1000,
                api_calls=1,
                duration_seconds=1.0,
                success=True,
            ))

        assert len(tracker.metrics) == 3

    def test_start_and_finish_pipeline(self, tmp_path):
        """start_pipeline → record → finish_pipeline should aggregate correctly."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))

        tracker.start_pipeline("Test Topic")
        assert tracker.pipeline_metrics is not None
        assert tracker.pipeline_metrics.topic == "Test Topic"

        tracker.record(AgentMetrics(
            agent_name="Agent1",
            model_used="mimo-v2.5-pro",
            input_tokens=1000,
            output_tokens=2000,
            total_tokens=3000,
            api_calls=2,
            duration_seconds=5.0,
            success=True,
        ))
        tracker.record(AgentMetrics(
            agent_name="Agent2",
            model_used="mimo-v2-flash",
            input_tokens=500,
            output_tokens=500,
            total_tokens=1000,
            api_calls=1,
            duration_seconds=2.0,
            success=True,
        ))

        result = tracker.finish_pipeline()

        assert isinstance(result, PipelineMetrics)
        assert result.total_input_tokens == 1500
        assert result.total_output_tokens == 2500
        assert result.total_tokens == 4000
        assert result.total_api_calls == 3
        assert result.total_cost_usd > 0
        assert result.completed_at is not None

    def test_finish_without_start_raises(self, tmp_path):
        """finish_pipeline() without start_pipeline() should raise RuntimeError."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))
        with pytest.raises(RuntimeError, match="Pipeline not started"):
            tracker.finish_pipeline()

    def test_save_report(self, tmp_path):
        """save_report should write a JSON file to disk."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))
        tracker.start_pipeline("Save Test")
        tracker.record(AgentMetrics(
            agent_name="TestAgent",
            model_used="mimo-v2.5-pro",
            input_tokens=100,
            output_tokens=200,
            total_tokens=300,
            api_calls=1,
            duration_seconds=1.0,
            success=True,
        ))
        tracker.finish_pipeline()

        path = tracker.save_report("test_report.json")
        assert path is not None
        assert Path(path).exists()

        saved = json.loads(Path(path).read_text())
        assert saved["topic"] == "Save Test"

    def test_save_report_without_pipeline_is_noop(self, tmp_path):
        """save_report without a started pipeline should do nothing."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))
        result = tracker.save_report()
        assert result is None

    def test_summary(self, tmp_path):
        """summary() should return a dict with topic, tokens, cost, agents."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))
        tracker.start_pipeline("Summary Test")
        tracker.record(AgentMetrics(
            agent_name="Agent1",
            model_used="mimo-v2.5-pro",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,
            api_calls=1,
            duration_seconds=2.0,
            success=True,
        ))
        tracker.finish_pipeline()

        s = tracker.summary()
        assert s["topic"] == "Summary Test"
        assert s["total_tokens"] == 1500
        assert s["total_api_calls"] == 1
        assert "Agent1" in s["agents"]

    def test_summary_without_pipeline(self, tmp_path):
        """summary() without pipeline should return empty dict."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))
        assert tracker.summary() == {}

    def test_cost_calculated_on_record(self, tmp_path):
        """Recording a metric should automatically compute cost_usd."""
        tracker = AnalyticsTracker(output_dir=str(tmp_path))

        metric = AgentMetrics(
            agent_name="CostTest",
            model_used="mimo-v2.5-pro",
            input_tokens=10_000,
            output_tokens=20_000,
            total_tokens=30_000,
            api_calls=1,
            duration_seconds=1.0,
            success=True,
        )
        tracker.record(metric)

        expected = estimate_cost("mimo-v2.5-pro", 10_000, 20_000)
        assert tracker.metrics[0].cost_usd == pytest.approx(expected, abs=1e-6)

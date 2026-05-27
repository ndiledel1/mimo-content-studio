"""MiMo Content Studio — Streamlit Dashboard.

Interactive web interface for running the content pipeline, viewing results,
tracking token usage, and managing exports.

Usage:
    streamlit run src/dashboard/app.py
    # or via CLI:
    python -m src.main dashboard
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import streamlit as st

# Conditional imports — graceful degradation if plotly isn't installed
try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

import pandas as pd

from src.config import AppConfig, load_config
from src.models.schemas import (
    AgentMetrics,
    ContentPackage,
    ContentType,
    PipelineMetrics,
    ToneStyle,
)
from src.pipeline.orchestrator import PipelineOrchestrator
from src.utils.analytics import AnalyticsTracker, PRICING

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="MiMo Content Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------

def _init_session():
    """Initialize session state keys."""
    defaults = {
        "pipeline_running": False,
        "current_package": None,
        "pipeline_metrics": None,
        "run_history": [],
        "error": None,
        "progress_stage": "",
        "progress_pct": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_session()


# ---------------------------------------------------------------------------
# Sidebar — configuration
# ---------------------------------------------------------------------------

def _render_sidebar() -> AppConfig:
    """Render the sidebar configuration panel and return config."""
    with st.sidebar:
        st.image("https://img.shields.io/badge/MiMo-Content_Studio-cyan?style=for-the-badge", use_container_width=True)
        st.divider()

        st.subheader("⚙️ Configuration")

        config = load_config()

        # API settings
        with st.expander("🔑 API Settings", expanded=not config.mimo.api_key):
            api_key = st.text_input(
                "API Key",
                value=config.mimo.api_key,
                type="password",
                help="Your MiMo API key. Set MIMO_API_KEY env var for persistence.",
            )
            base_url = st.text_input("Base URL", value=config.mimo.base_url)

            col1, col2 = st.columns(2)
            with col1:
                model_pro = st.text_input("Pro Model", value=config.mimo.model_pro)
            with col2:
                model_flash = st.text_input("Flash Model", value=config.mimo.model_flash)

        # Generation params
        with st.expander("🎛️ Generation Parameters"):
            temperature = st.slider("Temperature", 0.0, 2.0, config.mimo.temperature, 0.05)
            top_p = st.slider("Top-P", 0.0, 1.0, config.mimo.top_p, 0.05)
            max_tokens = st.number_input("Max Tokens", 256, 32768, config.mimo.max_completion_tokens, 256)

        # Pipeline settings
        with st.expander("🔧 Pipeline"):
            output_dir = st.text_input("Output Directory", value=config.pipeline.output_dir)
            min_quality = st.slider("Min Quality Score", 0.0, 1.0, config.pipeline.min_quality_score, 0.05)

        # Apply overrides
        config.mimo.api_key = api_key
        config.mimo.base_url = base_url
        config.mimo.model_pro = model_pro
        config.mimo.model_flash = model_flash
        config.mimo.temperature = temperature
        config.mimo.top_p = top_p
        config.mimo.max_completion_tokens = max_tokens
        config.pipeline.output_dir = output_dir
        config.pipeline.min_quality_score = min_quality

        # Pricing reference
        with st.expander("💰 Pricing (per 1M tokens)"):
            for model, prices in PRICING.items():
                short = model.replace("mimo-", "")
                st.text(f"{short}: in=${prices['input']:.3f}  out=${prices['output']:.3f}")

        st.divider()
        st.caption("MiMo Content Studio v1.0")
        st.caption(f"Session started: {datetime.now().strftime('%H:%M:%S')}")

    return config


# ---------------------------------------------------------------------------
# Main content area
# ---------------------------------------------------------------------------

def _run_pipeline(topic: str, content_type: str, style: str, config: AppConfig):
    """Execute the pipeline and update session state."""
    st.session_state.pipeline_running = True
    st.session_state.error = None
    st.session_state.current_package = None
    st.session_state.pipeline_metrics = None

    tracker = AnalyticsTracker(output_dir=config.pipeline.output_dir)
    orchestrator = PipelineOrchestrator(config=config, tracker=tracker)

    ct = ContentType(content_type)

    progress_bar = st.progress(0, text="Initializing pipeline…")
    status_text = st.empty()

    stages = [
        ("Research", 1, True),
        ("Script", 2, True),
        ("Visual + Voice", 4, False),
        ("SEO", 5, False),
        ("Quality", 6, False),
    ]

    try:
        # Use the synchronous wrapper
        status_text.info("🔍 Running Research agent…")
        progress_bar.progress(1 / 6, text="Stage 1/6: Research")

        # We run the full pipeline (it handles all stages internally)
        start = time.time()
        package = orchestrator.run(topic, content_type=ct, style=style)
        elapsed = time.time() - start

        progress_bar.progress(1.0, text="Pipeline complete!")
        status_text.success(f"✅ Pipeline completed in {elapsed:.1f}s")

        st.session_state.current_package = package
        st.session_state.pipeline_metrics = tracker.pipeline_metrics

        # Add to history
        st.session_state.run_history.append({
            "timestamp": datetime.now().isoformat(),
            "topic": topic,
            "type": content_type,
            "style": style,
            "duration": elapsed,
            "tokens": package.total_tokens_used,
            "cost": package.total_cost_usd,
            "quality": package.quality.overall_score if package.quality else 0,
            "approved": package.quality.approved if package.quality else False,
        })

    except Exception as exc:
        progress_bar.progress(0, text="Pipeline failed")
        status_text.error(f"❌ Pipeline failed: {exc}")
        st.session_state.error = str(exc)
    finally:
        st.session_state.pipeline_running = False


def _render_topic_input(config: AppConfig):
    """Render the topic input form."""
    st.subheader("📝 Content Generation")

    with st.form("pipeline_form", clear_on_submit=False):
        col1, col2, col3 = st.columns([3, 1, 1])

        with col1:
            topic = st.text_input(
                "Topic",
                placeholder="e.g., The Future of AI in Healthcare",
                help="Enter the content topic or subject.",
            )

        with col2:
            content_type = st.selectbox(
                "Content Type",
                options=[ct.value for ct in ContentType],
                index=0,
            )

        with col3:
            style = st.selectbox(
                "Style",
                options=[ts.value for ts in ToneStyle],
                index=0,
            )

        submitted = st.form_submit_button(
            "🚀 Generate Content",
            use_container_width=True,
            disabled=st.session_state.pipeline_running,
        )

    if submitted and topic:
        _run_pipeline(topic, content_type, style, config)


def _render_package_results():
    """Render the content package results."""
    package: Optional[ContentPackage] = st.session_state.current_package
    if not package:
        return

    st.divider()
    st.subheader("📊 Results")

    # Key metrics row
    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            "Words",
            value=f"{package.script.word_count:,}" if package.script else "—",
        )
    with col2:
        st.metric(
            "Sections",
            value=len(package.script.sections) if package.script else 0,
        )
    with col3:
        st.metric(
            "Tokens Used",
            value=f"{package.total_tokens_used:,}",
        )
    with col4:
        st.metric(
            "API Calls",
            value=package.total_api_calls,
        )
    with col5:
        st.metric(
            "Est. Cost",
            value=f"${package.total_cost_usd:.4f}",
        )

    # Tabs for detailed views
    tab_script, tab_seo, tab_quality, tab_visuals, tab_export = st.tabs([
        "📄 Script", "🔍 SEO", "✅ Quality", "🎨 Visuals", "📤 Export"
    ])

    # Script tab
    with tab_script:
        if package.script:
            st.markdown(f"### {package.script.title}")

            st.markdown("**Hook:**")
            st.info(package.script.hook)

            for i, sec in enumerate(package.script.sections):
                with st.expander(f"📌 {sec.title}", expanded=i == 0):
                    st.markdown(sec.content)
                    if sec.visual_suggestions:
                        st.caption(f"Visual suggestions: {', '.join(sec.visual_suggestions)}")

            st.markdown("**Conclusion:**")
            st.write(package.script.conclusion)

            st.markdown("**Call to Action:**")
            st.success(package.script.call_to_action)
        else:
            st.warning("No script generated.")

    # SEO tab
    with tab_seo:
        if package.seo:
            seo = package.seo
            col1, col2 = st.columns(2)

            with col1:
                st.metric("SEO Score", f"{seo.seo_score:.0%}")
                st.metric("Readability", f"{seo.readability_score:.0%}")

            with col2:
                st.markdown("**Title:**")
                st.write(seo.title)
                st.markdown("**Meta Description:**")
                st.write(seo.meta_description)

            st.markdown("**Keywords:**")
            st.write(", ".join(f"`{k}`" for k in seo.keywords))

            if seo.tags:
                st.markdown("**Tags:**")
                st.write(", ".join(f"`{t}`" for t in seo.tags))

            if seo.hashtags:
                st.markdown("**Hashtags:**")
                st.write(" ".join(f"#{h}" for h in seo.hashtags))

            if seo.suggestions:
                st.markdown("**Suggestions:**")
                for s in seo.suggestions:
                    st.write(f"- {s}")
        else:
            st.warning("SEO analysis not available.")

    # Quality tab
    with tab_quality:
        if package.quality:
            q = package.quality

            col1, col2 = st.columns(2)
            with col1:
                st.metric("Overall Score", f"{q.overall_score:.0%}")
                st.metric("Approved", "✅ Yes" if q.approved else "❌ No")
            with col2:
                st.metric("Accuracy", f"{q.accuracy_score:.0%}")
                st.metric("Engagement", f"{q.engagement_score:.0%}")

            col3, col4 = st.columns(2)
            with col3:
                st.metric("Clarity", f"{q.clarity_score:.0%}")
            with col4:
                st.metric("Originality", f"{q.originality_score:.0%}")

            # Quality scores chart
            if HAS_PLOTLY:
                scores = {
                    "Accuracy": q.accuracy_score,
                    "Engagement": q.engagement_score,
                    "Clarity": q.clarity_score,
                    "Originality": q.originality_score,
                }
                fig = px.bar(
                    x=list(scores.keys()),
                    y=list(scores.values()),
                    labels={"x": "Dimension", "y": "Score"},
                    color=list(scores.values()),
                    color_continuous_scale="RdYlGn",
                    range_y=[0, 1],
                    title="Quality Scores by Dimension",
                )
                fig.update_layout(showlegend=False, height=350)
                st.plotly_chart(fig, use_container_width=True)
            else:
                # Fallback: simple progress bars
                for name, score in [
                    ("Accuracy", q.accuracy_score),
                    ("Engagement", q.engagement_score),
                    ("Clarity", q.clarity_score),
                    ("Originality", q.originality_score),
                ]:
                    st.progress(score, text=f"{name}: {score:.0%}")

            if q.feedback:
                st.markdown("**Feedback:**")
                for fb in q.feedback:
                    st.write(f"- {fb}")

            if q.suggestions:
                st.markdown("**Suggestions:**")
                for s in q.suggestions:
                    st.write(f"- {s}")
        else:
            st.warning("Quality report not available.")

    # Visuals tab
    with tab_visuals:
        if package.visuals:
            for i, v in enumerate(package.visuals):
                with st.expander(f"🎨 {v.asset_type}: {v.description[:60]}"):
                    st.write(f"**Description:** {v.description}")
                    st.write(f"**Suggested Use:** {v.suggested_use}")
                    st.write(f"**Quality Score:** {v.quality_score:.0%}")
                    if v.alt_text:
                        st.write(f"**Alt Text:** {v.alt_text}")
                    if v.tags:
                        st.write(f"**Tags:** {', '.join(v.tags)}")
        else:
            st.info("No visual assets generated.")

    # Export tab
    with tab_export:
        st.markdown("### Export Content Package")

        col1, col2, col3 = st.columns(3)

        with col1:
            json_data = package.model_dump_json(indent=2)
            st.download_button(
                label="📥 Download JSON",
                data=json_data,
                file_name=f"content_{package.topic.replace(' ', '_')[:30]}.json",
                mime="application/json",
                use_container_width=True,
            )

        with col2:
            # Markdown export
            md_lines = []
            if package.script:
                md_lines.append(f"# {package.script.title}\n")
                md_lines.append(f"**Type:** {package.content_type.value} | **Words:** {package.script.word_count}\n")
                md_lines.append(f"## Hook\n{package.script.hook}\n")
                for sec in package.script.sections:
                    md_lines.append(f"## {sec.title}\n{sec.content}\n")
                md_lines.append(f"## Conclusion\n{package.script.conclusion}\n")
                md_lines.append(f"## Call to Action\n{package.script.call_to_action}\n")

            md_data = "\n".join(md_lines)
            st.download_button(
                label="📥 Download Markdown",
                data=md_data,
                file_name=f"content_{package.topic.replace(' ', '_')[:30]}.md",
                mime="text/markdown",
                use_container_width=True,
            )

        with col3:
            # Plain text export
            txt_lines = []
            if package.script:
                txt_lines.append(package.script.title)
                txt_lines.append("=" * len(package.script.title))
                txt_lines.append(f"\n{package.script.hook}\n")
                for sec in package.script.sections:
                    txt_lines.append(f"\n{sec.title}\n{'-' * len(sec.title)}\n{sec.content}")
                txt_lines.append(f"\nConclusion:\n{package.script.conclusion}")
                txt_lines.append(f"\nCall to Action:\n{package.script.call_to_action}")

            txt_data = "\n".join(txt_lines)
            st.download_button(
                label="📥 Download Text",
                data=txt_data,
                file_name=f"content_{package.topic.replace(' ', '_')[:30]}.txt",
                mime="text/plain",
                use_container_width=True,
            )


def _render_token_usage_charts():
    """Render token usage and cost charts from pipeline metrics."""
    metrics: Optional[PipelineMetrics] = st.session_state.pipeline_metrics
    if not metrics or not metrics.agents:
        return

    st.divider()
    st.subheader("📈 Token Usage & Costs")

    # Agent metrics table
    agent_data = []
    for a in metrics.agents:
        agent_data.append({
            "Agent": a.agent_name,
            "Model": a.model_used.replace("mimo-", ""),
            "Input Tokens": a.input_tokens,
            "Output Tokens": a.output_tokens,
            "Total Tokens": a.total_tokens,
            "API Calls": a.api_calls,
            "Duration (s)": round(a.duration_seconds, 2),
            "Cost ($)": round(a.cost_usd, 4),
            "Status": "✅" if a.success else "❌",
        })

    df = pd.DataFrame(agent_data)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Agent Performance**")
        st.dataframe(
            df[["Agent", "Total Tokens", "API Calls", "Duration (s)", "Cost ($)", "Status"]],
            use_container_width=True,
            hide_index=True,
        )

    with col2:
        if HAS_PLOTLY:
            # Token distribution pie chart
            fig_tokens = px.pie(
                df,
                values="Total Tokens",
                names="Agent",
                title="Token Distribution by Agent",
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_tokens.update_traces(textposition="inside", textinfo="percent+label")
            fig_tokens.update_layout(height=350)
            st.plotly_chart(fig_tokens, use_container_width=True)
        else:
            st.bar_chart(df.set_index("Agent")["Total Tokens"])

    # Cost breakdown
    col3, col4 = st.columns(2)

    with col3:
        if HAS_PLOTLY:
            fig_cost = px.bar(
                df,
                x="Agent",
                y="Cost ($)",
                title="Cost Breakdown by Agent",
                color="Cost ($)",
                color_continuous_scale="Blues",
            )
            fig_cost.update_layout(height=350, showlegend=False)
            st.plotly_chart(fig_cost, use_container_width=True)
        else:
            st.bar_chart(df.set_index("Agent")["Cost ($)"])

    with col4:
        if HAS_PLOTLY:
            fig_tokens_bar = go.Figure()
            fig_tokens_bar.add_trace(go.Bar(
                name="Input",
                x=df["Agent"],
                y=df["Input Tokens"],
                marker_color="#636EFA",
            ))
            fig_tokens_bar.add_trace(go.Bar(
                name="Output",
                x=df["Agent"],
                y=df["Output Tokens"],
                marker_color="#EF553B",
            ))
            fig_tokens_bar.update_layout(
                barmode="stack",
                title="Input vs Output Tokens by Agent",
                height=350,
            )
            st.plotly_chart(fig_tokens_bar, use_container_width=True)
        else:
            st.dataframe(df[["Agent", "Input Tokens", "Output Tokens"]], hide_index=True)

    # Totals
    st.markdown("---")
    tcol1, tcol2, tcol3, tcol4 = st.columns(4)
    with tcol1:
        st.metric("Total Input Tokens", f"{metrics.total_input_tokens:,}")
    with tcol2:
        st.metric("Total Output Tokens", f"{metrics.total_output_tokens:,}")
    with tcol3:
        st.metric("Total Cost", f"${metrics.total_cost_usd:.4f}")
    with tcol4:
        st.metric("Total Duration", f"{metrics.total_duration_seconds:.1f}s")


def _render_run_history():
    """Render historical run data."""
    history = st.session_state.run_history
    if not history:
        return

    st.divider()
    st.subheader("📜 Session History")

    df = pd.DataFrame(history)

    col1, col2 = st.columns(2)

    with col1:
        st.dataframe(
            df[["timestamp", "topic", "type", "tokens", "cost", "quality", "approved"]],
            use_container_width=True,
            hide_index=True,
            column_config={
                "timestamp": st.column_config.TextColumn("Time"),
                "topic": st.column_config.TextColumn("Topic"),
                "type": st.column_config.TextColumn("Type"),
                "tokens": st.column_config.NumberColumn("Tokens", format="%d"),
                "cost": st.column_config.NumberColumn("Cost ($)", format="$%.4f"),
                "quality": st.column_config.ProgressColumn("Quality", min_value=0, max_value=1),
                "approved": st.column_config.CheckboxColumn("Approved"),
            },
        )

    with col2:
        if HAS_PLOTLY and len(history) > 1:
            fig = px.line(
                df,
                x=df.index,
                y="tokens",
                title="Token Usage Over Runs",
                labels={"index": "Run #", "tokens": "Tokens"},
                markers=True,
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)


def _render_load_existing():
    """Allow loading and viewing existing content packages from disk."""
    st.divider()
    st.subheader("📂 Load Existing Package")

    config = load_config()
    output_path = Path(config.pipeline.output_dir)

    if not output_path.exists():
        st.info(f"Output directory does not exist: {output_path}")
        return

    json_files = sorted(output_path.glob("content_*.json"), reverse=True)

    if not json_files:
        st.info("No content packages found in the output directory.")
        return

    selected = st.selectbox(
        "Select a package to view",
        options=json_files,
        format_func=lambda f: f.name,
    )

    if st.button("Load Package", use_container_width=False):
        try:
            raw = selected.read_text(encoding="utf-8")
            package = ContentPackage.model_validate_json(raw)
            st.session_state.current_package = package
            st.success(f"Loaded: {selected.name}")
            st.rerun()
        except Exception as exc:
            st.error(f"Failed to load package: {exc}")


# ---------------------------------------------------------------------------
# Main app
# ---------------------------------------------------------------------------

def main():
    """Main dashboard application."""
    config = _render_sidebar()

    # Header
    st.title("🎬 MiMo Content Studio")
    st.caption("AI-powered content creation pipeline — powered by MiMo V2.5")

    # Validation warnings
    errors = config.validate()
    if errors:
        for err in errors:
            st.warning(f"⚠️ {err}")

    # Topic input
    _render_topic_input(config)

    # Results
    _render_package_results()

    # Token usage charts
    _render_token_usage_charts()

    # Run history
    _render_run_history()

    # Load existing
    _render_load_existing()


if __name__ == "__main__":
    main()

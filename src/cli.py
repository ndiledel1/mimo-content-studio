#!/usr/bin/env python3
"""MiMo Content Studio — Extended CLI.

Additional commands for configuration, status inspection, and export management.
Works alongside `src.main` to provide a comprehensive CLI experience.

Usage:
    python -m src.cli configure
    python -m src.cli status
    python -m src.cli export --input output/content_xxx.json --format markdown
    python -m src.cli list-runs
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree
from rich import box

from src.config import AppConfig, load_config, MiMoConfig, PipelineConfig
from src.models.schemas import ContentPackage, ContentType
from src.utils.analytics import AnalyticsTracker, PRICING

console = Console()


# ---------------------------------------------------------------------------
# configure — interactive .env setup
# ---------------------------------------------------------------------------

def _prompt_env(key: str, prompt_text: str, default: str = "", secret: bool = False) -> str:
    """Prompt for a value, returning the user input or default."""
    current = os.getenv(key, default)
    display = "****" if secret and current else current
    hint = f" [{display}]" if display else ""
    value = click.prompt(f"{prompt_text}{hint}", default=current or "", show_default=False)
    return value.strip()


@click.group()
def cli():
    """MiMo Content Studio — CLI Utilities."""
    pass


@cli.command()
@click.option("--non-interactive", is_flag=True, help="Generate a template .env without prompts.")
def configure(non_interactive: bool):
    """Configure MiMo Content Studio by creating/updating .env."""
    env_path = Path(".env")

    if non_interactive:
        template = """# MiMo Content Studio Configuration
# Generated on {date}

# MiMo API Settings
MIMO_API_KEY=your-api-key-here
MIMO_BASE_URL=https://api.xiaomimimo.com/v1
MIMO_MODEL_PRO=mimo-v2.5-pro
MIMO_MODEL_OMNI=mimo-v2.5
MIMO_MODEL_FLASH=mimo-v2-flash
MIMO_MODEL_TTS=mimo-v2.5-tts
MIMO_MODEL_TTS_CLONE=mimo-v2.5-tts-voiceclone
MIMO_MODEL_TTS_DESIGN=mimo-v2.5-tts-voicedesign

# Generation Parameters
TEMPERATURE=1.0
TOP_P=0.95
MAX_COMPLETION_TOKENS=4096

# Retry Settings
MAX_RETRIES=3
REQUEST_TIMEOUT=120

# Pipeline Settings
MAX_CONCURRENT_AGENTS=5
OUTPUT_DIR=./output
LOG_LEVEL=INFO
ENABLE_ANALYTICS=true
""".format(date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        env_path.write_text(template)
        console.print(f"[green]✓[/green] Template written to [bold]{env_path}[/bold]")
        console.print("[yellow]Edit .env and set your MIMO_API_KEY before running the pipeline.[/yellow]")
        return

    console.print(Panel("[bold cyan]MiMo Content Studio — Configuration[/bold cyan]", border_style="cyan"))
    console.print()

    # API settings
    console.rule("[bold]API Settings[/bold]")
    api_key = _prompt_env("MIMO_API_KEY", "MiMo API Key", secret=True)
    base_url = _prompt_env("MIMO_BASE_URL", "API Base URL", "https://api.xiaomimimo.com/v1")

    console.print()
    console.rule("[bold]Model Selection[/bold]")
    console.print("[dim]Press Enter to keep defaults[/dim]")
    model_pro = _prompt_env("MIMO_MODEL_PRO", "Pro model", "mimo-v2.5-pro")
    model_flash = _prompt_env("MIMO_MODEL_FLASH", "Flash model", "mimo-v2-flash")

    console.print()
    console.rule("[bold]Pipeline Settings[/bold]")
    output_dir = _prompt_env("OUTPUT_DIR", "Output directory", "./output")
    log_level = _prompt_env("LOG_LEVEL", "Log level (DEBUG/INFO/WARNING/ERROR)", "INFO")

    # Write .env
    env_content = f"""# MiMo Content Studio Configuration
# Updated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

MIMO_API_KEY={api_key}
MIMO_BASE_URL={base_url}
MIMO_MODEL_PRO={model_pro}
MIMO_MODEL_OMNI=mimo-v2.5
MIMO_MODEL_FLASH={model_flash}
MIMO_MODEL_TTS=mimo-v2.5-tts
MIMO_MODEL_TTS_CLONE=mimo-v2.5-tts-voiceclone
MIMO_MODEL_TTS_DESIGN=mimo-v2.5-tts-voicedesign

TEMPERATURE=1.0
TOP_P=0.95
MAX_COMPLETION_TOKENS=4096
MAX_RETRIES=3
REQUEST_TIMEOUT=120

MAX_CONCURRENT_AGENTS=5
OUTPUT_DIR={output_dir}
LOG_LEVEL={log_level}
ENABLE_ANALYTICS=true
"""
    env_path.write_text(env_content)
    console.print()
    console.print(f"[green]✓[/green] Configuration saved to [bold]{env_path}[/bold]")

    # Validate
    config = load_config()
    errors = config.validate()
    if errors:
        console.print("[yellow]⚠  Warnings:[/yellow]")
        for err in errors:
            console.print(f"  [yellow]•[/yellow] {err}")
    else:
        console.print("[green]✓[/green] Configuration is valid!")


# ---------------------------------------------------------------------------
# status — show current config state
# ---------------------------------------------------------------------------

@cli.command()
def status():
    """Show current configuration and system status."""
    config = load_config()

    console.print(Panel("[bold cyan]MiMo Content Studio — Status[/bold cyan]", border_style="cyan"))

    # Config tree
    tree = Tree("[bold]Configuration[/bold]")

    # API branch
    api_branch = tree.add("[cyan]MiMo API[/cyan]")
    api_branch.add(f"Base URL: {config.mimo.base_url}")
    api_branch.add(
        f"API Key: {'[green]✓ Set[/green]' if config.mimo.api_key else '[red]✗ Missing[/red]'}"
    )
    api_branch.add(f"Pro Model: {config.mimo.model_pro}")
    api_branch.add(f"Flash Model: {config.mimo.model_flash}")
    api_branch.add(f"Temperature: {config.mimo.temperature}")
    api_branch.add(f"Top-P: {config.mimo.top_p}")
    api_branch.add(f"Max Tokens: {config.mimo.max_completion_tokens:,}")

    # Pipeline branch
    pipe_branch = tree.add("[cyan]Pipeline[/cyan]")
    pipe_branch.add(f"Output Dir: {config.pipeline.output_dir}")
    pipe_branch.add(f"Log Level: {config.pipeline.log_level}")
    pipe_branch.add(f"Analytics: {'Enabled' if config.pipeline.enable_analytics else 'Disabled'}")
    pipe_branch.add(f"Max Concurrent: {config.pipeline.max_concurrent_agents}")
    pipe_branch.add(f"Min Quality Score: {config.pipeline.min_quality_score}")

    # Pricing branch
    price_branch = tree.add("[cyan]Pricing (per 1M tokens)[/cyan]")
    for model, prices in PRICING.items():
        short = model.replace("mimo-", "")
        price_branch.add(f"{short}: in=${prices['input']:.3f} out=${prices['output']:.3f}")

    console.print(tree)

    # Validation
    console.print()
    errors = config.validate()
    if errors:
        console.print("[bold red]Issues:[/bold red]")
        for err in errors:
            console.print(f"  [red]✗[/red] {err}")
    else:
        console.print("[green]✓[/green] All checks passed.")

    # Output directory contents
    output_path = Path(config.pipeline.output_dir)
    if output_path.exists():
        json_files = sorted(output_path.glob("*.json"), reverse=True)
        if json_files:
            console.print(f"\n[bold]Recent outputs ({len(json_files)} files):[/bold]")
            for f in json_files[:10]:
                size_kb = f.stat().st_size / 1024
                mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                console.print(f"  [dim]{mtime}[/dim]  {f.name}  [dim]({size_kb:.1f} KB)[/dim]")
        else:
            console.print(f"\n[dim]Output directory is empty: {output_path}[/dim]")
    else:
        console.print(f"\n[dim]Output directory does not exist: {output_path}[/dim]")


# ---------------------------------------------------------------------------
# export — convert content package to different formats
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--input", "-i", "input_path", required=True, type=click.Path(exists=True),
              help="Path to content package JSON file.")
@click.option("--format", "-f", "fmt",
              type=click.Choice(["json", "markdown", "html", "text"], case_sensitive=False),
              default="markdown", show_default=True, help="Export format.")
@click.option("--output", "-o", type=click.Path(), default=None,
              help="Output file path (auto-generated if omitted).")
def export(input_path: str, fmt: str, output: Optional[str]):
    """Export a content package to different formats."""
    try:
        raw = Path(input_path).read_text(encoding="utf-8")
        package = ContentPackage.model_validate_json(raw)
    except Exception as exc:
        console.print(f"[red]Failed to load content package: {exc}[/red]")
        sys.exit(1)

    console.print(f"[cyan]Exporting:[/cyan] {package.topic} ({package.content_type.value})")

    output_path = Path(output) if output else None
    safe_name = package.topic.replace(" ", "_")[:40]

    if fmt == "json":
        content = package.model_dump_json(indent=2)
        out = output_path or Path(f"{safe_name}.json")

    elif fmt == "markdown":
        content = _to_markdown(package)
        out = output_path or Path(f"{safe_name}.md")

    elif fmt == "html":
        content = _to_html(package)
        out = output_path or Path(f"{safe_name}.html")

    elif fmt == "text":
        content = _to_text(package)
        out = output_path or Path(f"{safe_name}.txt")

    else:
        console.print(f"[red]Unknown format: {fmt}[/red]")
        sys.exit(1)

    out.write_text(content, encoding="utf-8")
    size_kb = out.stat().st_size / 1024
    console.print(f"[green]✓[/green] Exported to [bold]{out}[/bold] ({size_kb:.1f} KB)")


def _to_markdown(package: ContentPackage) -> str:
    """Convert ContentPackage to Markdown."""
    lines = []

    if package.script:
        lines.append(f"# {package.script.title}\n")
        lines.append(f"**Type:** {package.content_type.value}  ")
        lines.append(f"**Tone:** {package.script.tone.value}  ")
        lines.append(f"**Words:** {package.script.word_count}  ")
        lines.append(f"**Generated:** {package.created_at.strftime('%Y-%m-%d %H:%M UTC')}\n")

        lines.append(f"## Hook\n{package.script.hook}\n")

        for sec in package.script.sections:
            lines.append(f"## {sec.title}\n{sec.content}\n")

        lines.append(f"## Conclusion\n{package.script.conclusion}\n")
        lines.append(f"## Call to Action\n{package.script.call_to_action}\n")

    if package.seo:
        lines.append("---\n## SEO Metadata\n")
        lines.append(f"**Title:** {package.seo.title}  ")
        lines.append(f"**Meta Description:** {package.seo.meta_description}  ")
        lines.append(f"**SEO Score:** {package.seo.seo_score:.0%}  ")
        lines.append(f"**Keywords:** {', '.join(package.seo.keywords)}\n")

    if package.quality:
        lines.append("---\n## Quality Report\n")
        lines.append(f"- **Overall:** {package.quality.overall_score:.0%}")
        lines.append(f"- **Accuracy:** {package.quality.accuracy_score:.0%}")
        lines.append(f"- **Engagement:** {package.quality.engagement_score:.0%}")
        lines.append(f"- **Clarity:** {package.quality.clarity_score:.0%}")
        lines.append(f"- **Originality:** {package.quality.originality_score:.0%}")
        lines.append(f"- **Approved:** {'Yes' if package.quality.approved else 'No'}\n")

    lines.append(f"\n---\n*Generated by MiMo Content Studio — {package.total_tokens_used:,} tokens, ${package.total_cost_usd:.4f}*")

    return "\n".join(lines)


def _to_html(package: ContentPackage) -> str:
    """Convert ContentPackage to HTML."""
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="UTF-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">',
    ]

    title = package.script.title if package.script else package.topic
    parts.append(f"  <title>{_esc(title)}</title>")
    parts.append("  <style>")
    parts.append("    body { font-family: -apple-system, sans-serif; max-width: 800px; margin: 2rem auto; padding: 0 1rem; line-height: 1.6; color: #333; }")
    parts.append("    h1 { color: #1a1a2e; } h2 { color: #16213e; border-bottom: 2px solid #0f3460; padding-bottom: 0.3rem; }")
    parts.append("    .meta { background: #f0f0f0; padding: 1rem; border-radius: 8px; margin: 1rem 0; }")
    parts.append("    .quality { background: #e8f5e9; padding: 1rem; border-radius: 8px; }")
    parts.append("    footer { margin-top: 2rem; color: #666; font-size: 0.85rem; border-top: 1px solid #ddd; padding-top: 1rem; }")
    parts.append("  </style>")
    parts.append("</head><body>")

    if package.script:
        parts.append(f"  <h1>{_esc(package.script.title)}</h1>")
        parts.append('  <div class="meta">')
        parts.append(f"    <p><strong>Type:</strong> {_esc(package.content_type.value)} | <strong>Tone:</strong> {_esc(package.script.tone.value)} | <strong>Words:</strong> {package.script.word_count}</p>")
        parts.append("  </div>")
        parts.append(f"  <h2>Hook</h2><p>{_esc(package.script.hook)}</p>")
        for sec in package.script.sections:
            parts.append(f"  <h2>{_esc(sec.title)}</h2><p>{_esc(sec.content)}</p>")
        parts.append(f"  <h2>Conclusion</h2><p>{_esc(package.script.conclusion)}</p>")
        parts.append(f"  <h2>Call to Action</h2><p>{_esc(package.script.call_to_action)}</p>")

    if package.quality:
        q = package.quality
        parts.append('  <div class="quality">')
        parts.append(f"    <h2>Quality Report</h2>")
        parts.append(f"    <p>Overall: {q.overall_score:.0%} | Accuracy: {q.accuracy_score:.0%} | Engagement: {q.engagement_score:.0%} | Clarity: {q.clarity_score:.0%}</p>")
        parts.append(f"    <p><strong>Approved:</strong> {'Yes ✓' if q.approved else 'No ✗'}</p>")
        parts.append("  </div>")

    parts.append(f"  <footer>Generated by MiMo Content Studio — {package.total_tokens_used:,} tokens, ${package.total_cost_usd:.4f}</footer>")
    parts.append("</body></html>")
    return "\n".join(parts)


def _to_text(package: ContentPackage) -> str:
    """Convert ContentPackage to plain text."""
    lines = []
    if package.script:
        lines.append(package.script.title.upper())
        lines.append("=" * len(package.script.title))
        lines.append(f"Type: {package.content_type.value} | Tone: {package.script.tone.value}")
        lines.append(f"Words: {package.script.word_count}\n")

        lines.append(f"HOOK:\n{package.script.hook}\n")
        for sec in package.script.sections:
            lines.append(f"{sec.title.upper()}:\n{sec.content}\n")
        lines.append(f"CONCLUSION:\n{package.script.conclusion}\n")
        lines.append(f"CALL TO ACTION:\n{package.script.call_to_action}\n")

    if package.quality:
        q = package.quality
        lines.append(f"QUALITY: {q.overall_score:.0%} | Approved: {'Yes' if q.approved else 'No'}")

    return "\n".join(lines)


def _esc(s: str) -> str:
    """Basic HTML escaping."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ---------------------------------------------------------------------------
# list-runs — show past pipeline runs
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--dir", "-d", "output_dir", default="./output", show_default=True,
              help="Output directory to scan.")
@click.option("--limit", "-n", default=20, show_default=True, help="Max runs to display.")
def list_runs(output_dir: str, limit: int):
    """List past pipeline runs from the output directory."""
    out = Path(output_dir)
    if not out.exists():
        console.print(f"[yellow]Directory not found: {out}[/yellow]")
        return

    content_files = sorted(out.glob("content_*.json"), reverse=True)
    report_files = sorted(out.glob("report_*.json"), reverse=True)

    if not content_files and not report_files:
        console.print("[dim]No runs found.[/dim]")
        return

    # Content packages
    if content_files:
        table = Table(
            title="Content Packages",
            show_header=True,
            header_style="bold magenta",
            box=box.ROUNDED,
        )
        table.add_column("#", style="dim", width=3)
        table.add_column("File", style="cyan", max_width=50)
        table.add_column("Size", justify="right", width=8)
        table.add_column("Modified", width=16)

        for i, f in enumerate(content_files[:limit], 1):
            size_kb = f.stat().st_size / 1024
            mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            table.add_row(str(i), f.name, f"{size_kb:.1f} KB", mtime)

        console.print(table)

    # Analytics reports
    if report_files:
        console.print()
        table = Table(
            title="Analytics Reports",
            show_header=True,
            header_style="bold magenta",
            box=box.ROUNDED,
        )
        table.add_column("#", style="dim", width=3)
        table.add_column("File", style="cyan", max_width=50)
        table.add_column("Size", justify="right", width=8)
        table.add_column("Modified", width=16)

        for i, f in enumerate(report_files[:limit], 1):
            size_kb = f.stat().st_size / 1024
            mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            table.add_row(str(i), f.name, f"{size_kb:.1f} KB", mtime)

        console.print(table)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cli()

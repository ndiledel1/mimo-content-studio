#!/usr/bin/env python3
"""MiMo Content Studio — Main Entry Point.

Usage:
    python -m src.main run --topic "AI in Healthcare" --type article --style professional
    python -m src.main batch --file topics.txt
    python -m src.main dashboard
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TimeElapsedColumn,
)
from rich.table import Table
from rich.text import Text

from src.config import AppConfig, load_config
from src.models.schemas import ContentType, ToneStyle
from src.pipeline.orchestrator import PipelineOrchestrator
from src.utils.analytics import AnalyticsTracker

console = Console()
logger = logging.getLogger("mimo_studio")


def setup_logging(level: str = "INFO") -> None:
    """Configure logging with Rich handler."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(
                console=console,
                rich_tracebacks=True,
                markup=True,
                show_time=True,
            )
        ],
    )


def _print_banner() -> None:
    """Print the application banner."""
    banner = Text()
    banner.append("MiMo Content Studio", style="bold cyan")
    banner.append("\n")
    banner.append("AI-Powered Content Pipeline", style="dim")
    console.print(Panel(banner, border_style="cyan", expand=False))


def _validate_config(config: AppConfig) -> bool:
    """Validate config and print errors. Returns True if valid."""
    errors = config.validate()
    if errors:
        console.print("[bold red]Configuration Errors:[/bold red]")
        for err in errors:
            console.print(f"  [red]✗[/red] {err}")
        console.print(
            "\n[yellow]Hint: Run `python -m src.cli configure` to set up your .env file.[/yellow]"
        )
        return False
    return True


def _print_summary_table(package, elapsed: float) -> None:
    """Print a rich summary table of the pipeline results."""
    table = Table(
        title="Pipeline Summary",
        show_header=True,
        header_style="bold magenta",
        border_style="blue",
        expand=False,
    )
    table.add_column("Stage", style="cyan", width=16)
    table.add_column("Status", justify="center", width=10)
    table.add_column("Details", style="white", min_width=40)

    # Research
    research_ok = package.research is not None
    table.add_row(
        "Research",
        "[green]✓[/green]" if research_ok else "[red]✗[/red]",
        (
            f"{len(package.research.key_facts)} facts, "
            f"{len(package.research.sources)} sources"
            if research_ok
            else "Skipped"
        ),
    )

    # Script
    script_ok = package.script is not None
    table.add_row(
        "Script",
        "[green]✓[/green]" if script_ok else "[red]✗[/red]",
        (
            f"{package.script.word_count} words, "
            f"{len(package.script.sections)} sections"
            if script_ok
            else "Skipped"
        ),
    )

    # Visuals
    vis_count = len(package.visuals) if package.visuals else 0
    table.add_row(
        "Visuals",
        "[green]✓[/green]" if vis_count > 0 else "[yellow]~[/yellow]",
        f"{vis_count} assets generated" if vis_count > 0 else "Skipped (non-critical)",
    )

    # Voice
    voice_count = len(package.voice_outputs) if package.voice_outputs else 0
    table.add_row(
        "Voice",
        "[green]✓[/green]" if voice_count > 0 else "[yellow]~[/yellow]",
        f"{voice_count} audio outputs" if voice_count > 0 else "Skipped (non-critical)",
    )

    # SEO
    seo_ok = package.seo is not None
    table.add_row(
        "SEO",
        "[green]✓[/green]" if seo_ok else "[yellow]~[/yellow]",
        (
            f"Score: {package.seo.seo_score:.0%}, "
            f"{len(package.seo.keywords)} keywords"
            if seo_ok
            else "Skipped"
        ),
    )

    # Quality
    qual_ok = package.quality is not None
    if qual_ok:
        approved = "[green]APPROVED[/green]" if package.quality.approved else "[red]NEEDS WORK[/red]"
        qual_detail = (
            f"Overall: {package.quality.overall_score:.0%} | {approved}"
        )
    else:
        qual_detail = "Skipped"
    table.add_row(
        "Quality",
        "[green]✓[/green]" if qual_ok else "[yellow]~[/yellow]",
        qual_detail,
    )

    table.add_section()

    # Totals
    table.add_row(
        "Duration",
        "",
        f"{elapsed:.1f}s",
    )
    table.add_row(
        "Tokens",
        "",
        f"{package.total_tokens_used:,}",
    )
    table.add_row(
        "API Calls",
        "",
        f"{package.total_api_calls}",
    )
    table.add_row(
        "Est. Cost",
        "",
        f"${package.total_cost_usd:.4f}",
    )

    console.print()
    console.print(table)


def _print_package_panel(package) -> None:
    """Print a compact panel with key content info."""
    if not package.script:
        return

    lines = []
    lines.append(f"[bold]Title:[/bold] {package.script.title}")
    lines.append(f"[bold]Type:[/bold] {package.content_type.value}")
    lines.append(f"[bold]Tone:[/bold] {package.script.tone.value}")
    lines.append(f"[bold]Words:[/bold] {package.script.word_count}")
    lines.append(f"[bold]Sections:[/bold] {len(package.script.sections)}")
    if package.script.hook:
        hook_preview = package.script.hook[:120] + ("…" if len(package.script.hook) > 120 else "")
        lines.append(f"[bold]Hook:[/bold] {hook_preview}")

    console.print(
        Panel(
            "\n".join(lines),
            title="[cyan]Content Package[/cyan]",
            border_style="green",
            expand=False,
        )
    )


# ---------------------------------------------------------------------------
# CLI Group
# ---------------------------------------------------------------------------

@click.group()
@click.option("--log-level", default="INFO", help="Log level (DEBUG/INFO/WARNING/ERROR).")
@click.version_option(version="1.0.0", prog_name="mimo-content-studio")
def cli(log_level: str):
    """MiMo Content Studio — AI-powered content creation pipeline."""
    setup_logging(log_level)


# ---------------------------------------------------------------------------
# run — single topic
# ---------------------------------------------------------------------------

@cli.command()
@click.option(
    "--topic", "-t",
    required=True,
    help="Content topic or subject line.",
)
@click.option(
    "--type", "content_type",
    type=click.Choice([ct.value for ct in ContentType], case_sensitive=False),
    default="article",
    show_default=True,
    help="Content type to generate.",
)
@click.option(
    "--style", "-s",
    type=click.Choice([ts.value for ts in ToneStyle], case_sensitive=False),
    default="professional",
    show_default=True,
    help="Tone / style of the content.",
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    default=None,
    help="Output file path (auto-generated if omitted).",
)
@click.option(
    "--no-export",
    is_flag=True,
    default=False,
    help="Skip saving the content package to disk.",
)
def run(topic: str, content_type: str, style: str, output: Optional[str], no_export: bool):
    """Run the content pipeline for a single topic."""
    _print_banner()

    config = load_config()
    if not _validate_config(config):
        sys.exit(1)

    ct = ContentType(content_type)
    tracker = AnalyticsTracker(output_dir=config.pipeline.output_dir)
    orchestrator = PipelineOrchestrator(config=config, tracker=tracker)

    console.print(f"\n[bold cyan]Generating [white]{ct.value}[/white] on:[/bold cyan] {topic}")
    console.print(f"[dim]Style: {style}[/dim]\n")

    start = time.time()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Running pipeline…", total=6)

        # Run the pipeline
        try:
            package = orchestrator.run(topic, content_type=ct, style=style)
        except Exception as exc:
            progress.update(task, completed=6, description="[red]Pipeline failed[/red]")
            console.print(f"\n[bold red]Pipeline failed:[/bold red] {exc}")
            logger.exception("Pipeline execution failed")
            sys.exit(1)

        progress.update(task, completed=6, description="[green]Pipeline complete![/green]")

    elapsed = time.time() - start

    # Print results
    _print_package_panel(package)
    _print_summary_table(package, elapsed)

    # Export
    if not no_export:
        path = orchestrator.export_package(package, filename=output)
        console.print(f"\n[green]✓[/green] Exported to: [link=file://{path}]{path}[/link]")

    # Quality gate
    if package.quality and not package.quality.approved:
        console.print(
            "\n[yellow]⚠  Content did not pass quality review. "
            "Review suggestions above and consider re-running.[/yellow]"
        )
        sys.exit(2)


# ---------------------------------------------------------------------------
# batch — process multiple topics from a file
# ---------------------------------------------------------------------------

@cli.command()
@click.option(
    "--file", "-f",
    "filepath",
    required=True,
    type=click.Path(exists=True),
    help="Text file with one topic per line (lines starting with # are ignored).",
)
@click.option(
    "--type", "content_type",
    type=click.Choice([ct.value for ct in ContentType], case_sensitive=False),
    default="article",
    show_default=True,
    help="Content type for all topics.",
)
@click.option(
    "--style", "-s",
    type=click.Choice([ts.value for ts in ToneStyle], case_sensitive=False),
    default="professional",
    show_default=True,
    help="Tone / style for all topics.",
)
def batch(filepath: str, content_type: str, style: str):
    """Run the pipeline for multiple topics from a file."""
    _print_banner()

    config = load_config()
    if not _validate_config(config):
        sys.exit(1)

    # Parse topics
    raw = Path(filepath).read_text(encoding="utf-8").splitlines()
    topics = [line.strip() for line in raw if line.strip() and not line.strip().startswith("#")]

    if not topics:
        console.print("[red]No topics found in the file.[/red]")
        sys.exit(1)

    ct = ContentType(content_type)
    console.print(
        f"\n[bold cyan]Batch processing {len(topics)} topic(s) "
        f"as [white]{ct.value}[/white][/bold cyan]\n"
    )

    results: list[dict] = []

    for idx, topic in enumerate(topics, 1):
        console.rule(f"[bold]Topic {idx}/{len(topics)}: {topic}[/bold]")

        tracker = AnalyticsTracker(output_dir=config.pipeline.output_dir)
        orchestrator = PipelineOrchestrator(config=config, tracker=tracker)

        start = time.time()
        try:
            package = orchestrator.run(topic, content_type=ct, style=style)
            elapsed = time.time() - start

            path = orchestrator.export_package(package)

            results.append({
                "topic": topic,
                "status": "success",
                "words": package.script.word_count if package.script else 0,
                "quality": package.quality.overall_score if package.quality else 0.0,
                "cost": package.total_cost_usd,
                "tokens": package.total_tokens_used,
                "duration": elapsed,
                "output": path,
            })

            qual = f"{package.quality.overall_score:.0%}" if package.quality else "N/A"
            console.print(
                f"[green]✓[/green] {topic} — "
                f"{package.script.word_count if package.script else 0} words, "
                f"quality {qual}, ${package.total_cost_usd:.4f}, "
                f"{elapsed:.1f}s"
            )

        except Exception as exc:
            elapsed = time.time() - start
            results.append({
                "topic": topic,
                "status": "failed",
                "error": str(exc),
                "duration": elapsed,
            })
            console.print(f"[red]✗[/red] {topic} — FAILED: {exc}")
            logger.exception("Batch topic '%s' failed", topic)

        console.print()

    # Batch summary table
    table = Table(title="Batch Results", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=3)
    table.add_column("Topic", style="cyan", max_width=40)
    table.add_column("Status", justify="center", width=10)
    table.add_column("Words", justify="right", width=7)
    table.add_column("Quality", justify="right", width=8)
    table.add_column("Cost", justify="right", width=10)
    table.add_column("Time", justify="right", width=8)

    for i, r in enumerate(results, 1):
        status_str = "[green]✓[/green]" if r["status"] == "success" else "[red]✗[/red]"
        table.add_row(
            str(i),
            r["topic"][:40],
            status_str,
            str(r.get("words", "—")),
            f"{r.get('quality', 0):.0%}" if r.get("quality") else "—",
            f"${r.get('cost', 0):.4f}" if r.get("cost") is not None else "—",
            f"{r.get('duration', 0):.1f}s",
        )

    succeeded = sum(1 for r in results if r["status"] == "success")
    total_cost = sum(r.get("cost", 0) for r in results)
    total_tokens = sum(r.get("tokens", 0) for r in results)
    total_time = sum(r.get("duration", 0) for r in results)

    table.add_section()
    table.add_row(
        "",
        f"[bold]Total ({succeeded}/{len(results)} succeeded)[/bold]",
        "",
        "",
        "",
        f"${total_cost:.4f}",
        f"{total_time:.1f}s",
    )

    console.print(table)
    console.print(
        f"\n[dim]Total tokens: {total_tokens:,} | "
        f"Total cost: ${total_cost:.4f}[/dim]"
    )


# ---------------------------------------------------------------------------
# dashboard — launch Streamlit
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--port", "-p", default=8501, show_default=True, help="Port for Streamlit server.")
@click.option("--host", default="localhost", show_default=True, help="Host for Streamlit server.")
def dashboard(port: int, host: str):
    """Launch the Streamlit dashboard."""
    import subprocess

    dashboard_path = Path(__file__).parent / "dashboard" / "app.py"
    if not dashboard_path.exists():
        console.print(f"[red]Dashboard app not found at {dashboard_path}[/red]")
        sys.exit(1)

    console.print(f"[cyan]Launching dashboard on http://{host}:{port}[/cyan]")
    try:
        subprocess.run(
            [
                sys.executable, "-m", "streamlit", "run",
                str(dashboard_path),
                "--server.port", str(port),
                "--server.address", host,
                "--browser.gatherUsageStats", "false",
            ],
            check=True,
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Dashboard stopped.[/yellow]")
    except FileNotFoundError:
        console.print("[red]Streamlit not installed. Run: pip install streamlit[/red]")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cli()

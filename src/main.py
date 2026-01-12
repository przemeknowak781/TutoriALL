"""TutoriALL - AI-powered tutorial generator for desktop applications."""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import typer
from loguru import logger
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .core.config import settings
from .core.session import SessionStatus
from .llm.orchestrator import LLMOrchestrator
from .ui_recognition.windows_uia import WindowsUIAutomation

# Configure logging
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
    level=settings.log_level,
)

app = typer.Typer(
    name="tutoriall",
    help="AI-powered tutorial generator for desktop applications",
    add_completion=False,
)
console = Console(force_terminal=True)


def print_banner():
    """Print application banner."""
    banner = """
+--------------------------------------------+
|           TutoriALL v0.1.0                 |
|   AI-Powered Tutorial Generator            |
+--------------------------------------------+
"""
    console.print(banner, style="bold cyan")


@app.command()
def create(
    task: str = typer.Argument(..., help="What the tutorial should demonstrate"),
    application: str = typer.Option(
        ..., "--app", "-a", help="Target application name"
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output directory"
    ),
    no_record: bool = typer.Option(
        False, "--no-record", help="Plan only, don't record"
    ),
):
    """
    Create a new tutorial.

    Example:
        tutoriall create "Show how to use annotative dimensions" --app "AutoCAD"
    """
    print_banner()

    if output:
        settings.output_dir = output

    console.print(f"\n[bold]Task:[/bold] {task}")
    console.print(f"[bold]Application:[/bold] {application}")
    console.print(f"[bold]Output:[/bold] {settings.output_dir}\n")

    # Check API key
    if not settings.anthropic_api_key:
        console.print(
            "[red]Error: ANTHROPIC_API_KEY not set![/red]\n"
            "Please set your API key in .env file or environment variable."
        )
        raise typer.Exit(1)

    # Run the tutorial creation
    asyncio.run(_create_tutorial(task, application, not no_record))


async def _create_tutorial(task: str, application: str, auto_execute: bool):
    """Async tutorial creation."""
    orchestrator = LLMOrchestrator()

    console.print("[yellow]Planning tutorial...[/yellow]")

    session = await orchestrator.create_tutorial(
        task=task,
        application=application,
        auto_execute=auto_execute,
    )

    # Display results
    console.print()

    if session.status == SessionStatus.COMPLETED:
        console.print(Panel(
            f"[green]Tutorial created successfully![/green]\n\n"
            f"Video: {session.video_path}\n"
            f"Script: {session.script_path}\n"
            f"Session ID: {session.id}",
            title="Success",
            border_style="green",
        ))
    elif session.status == SessionStatus.FAILED:
        console.print(Panel(
            f"[red]Tutorial creation failed[/red]\n\n"
            f"Error: {session.error}",
            title="Error",
            border_style="red",
        ))
    else:
        console.print(Panel(
            f"[yellow]Tutorial status: {session.status.value}[/yellow]\n\n"
            f"Plan created with {len(session.plan.steps) if session.plan else 0} steps",
            title="Partial Success",
            border_style="yellow",
        ))


@app.command()
def list_windows():
    """List all visible windows."""
    print_banner()

    uia = WindowsUIAutomation()
    windows = uia.list_windows()

    table = Table(title="Visible Windows")
    table.add_column("Title", style="cyan")
    table.add_column("Process ID", style="green")
    table.add_column("Size", style="yellow")

    for win in windows:
        if win.get("visible") and win.get("title"):
            bounds = win.get("bounds", {})
            size = f"{bounds.get('width', 0)}x{bounds.get('height', 0)}"
            table.add_row(
                win.get("title", "")[:50],
                str(win.get("process_id", "")),
                size,
            )

    console.print(table)


@app.command()
def test_recording(
    duration: int = typer.Option(5, "--duration", "-d", help="Recording duration in seconds"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
):
    """Test screen recording functionality."""
    print_banner()

    from .recording.screen_recorder import ScreenRecorder

    recorder = ScreenRecorder()

    console.print(f"[yellow]Recording for {duration} seconds...[/yellow]")

    asyncio.run(_test_recording(recorder, duration, output))


async def _test_recording(recorder, duration: int, output: Path | None):
    """Run recording test."""
    output_path = output or (settings.output_dir / "test_recording.mp4")

    await recorder.start_recording(output_path)

    # Add some test timestamps
    for i in range(duration):
        await asyncio.sleep(1)
        recorder.mark_timestamp(
            event=f"test_event_{i + 1}",
            description=f"Test event at second {i + 1}",
            narration=f"This is second {i + 1} of the test recording.",
        )
        console.print(f"  [{i + 1}/{duration}] Marking timestamp...")

    result = await recorder.stop_recording()

    if result.success:
        console.print(Panel(
            f"[green]Recording test successful![/green]\n\n"
            f"Video: {result.video_path}\n"
            f"Duration: {result.duration:.1f}s\n"
            f"Timestamps: {result.timestamps_path}",
            title="Success",
            border_style="green",
        ))
    else:
        console.print(f"[red]Recording failed: {result.error}[/red]")


@app.command()
def test_ui(
    application: str = typer.Argument(..., help="Application window title"),
):
    """Test UI recognition on an application."""
    print_banner()

    from .ui_recognition.windows_uia import WindowsUIAutomation

    uia = WindowsUIAutomation()

    console.print(f"[yellow]Looking for window: {application}[/yellow]")

    window = uia.find_window(application)

    if not window:
        console.print(f"[red]Window not found: {application}[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Found window: {window.name}[/green]")
    console.print(f"  Bounds: {window.bounds}")

    # Build UI tree
    console.print("\n[yellow]Building UI tree (depth=3)...[/yellow]")
    uia.get_window_tree(window, max_depth=3)

    # Show element count
    def count_elements(element):
        count = 1
        for child in element.children:
            count += count_elements(child)
        return count

    total = count_elements(window)
    console.print(f"[green]Found {total} UI elements[/green]")

    # Show some top-level elements
    table = Table(title="Top-level UI Elements")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="green")
    table.add_column("Text", style="yellow")

    for child in window.children[:15]:
        table.add_row(
            child.name[:40] if child.name else "-",
            child.element_type.value,
            (child.text[:30] + "...") if len(child.text) > 30 else child.text,
        )

    console.print(table)


@app.command()
def version():
    """Show version information."""
    from . import __version__

    console.print(f"TutoriALL version {__version__}")
    console.print(f"Python {sys.version}")


@app.command()
def config():
    """Show current configuration."""
    print_banner()

    table = Table(title="Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Output directory", str(settings.output_dir))
    table.add_row("Claude model", settings.claude_model)
    table.add_row("Video FPS", str(settings.video_fps))
    table.add_row("Video quality", settings.video_quality)
    table.add_row("Log level", settings.log_level)
    table.add_row(
        "API key configured",
        "[green]Yes[/green]" if settings.anthropic_api_key else "[red]No[/red]",
    )

    console.print(table)


if __name__ == "__main__":
    app()

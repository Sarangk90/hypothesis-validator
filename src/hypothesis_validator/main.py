"""CLI entry point for hypothesis validator."""

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console

from hypothesis_validator.orchestrator import HypothesisValidator


# Load environment variables from .env file
load_dotenv()

console = Console()


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments namespace.
    """
    parser = argparse.ArgumentParser(
        prog="hypothesis-validator",
        description="Validate business hypotheses using multi-agent AI analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate a hypothesis from command line
  python -m hypothesis_validator "AI-powered code review tool for enterprise"

  # Validate from a file
  python -m hypothesis_validator hypothesis.txt

  # With custom options
  python -m hypothesis_validator hypothesis.txt --max-iterations 5 --output report.md

  # Quick mode (fewer iterations)
  python -m hypothesis_validator "My idea" --max-iterations 1 --confidence 0.5
        """,
    )

    parser.add_argument(
        "hypothesis",
        type=str,
        help="Hypothesis text or path to a file containing the hypothesis",
    )

    parser.add_argument(
        "-i", "--max-iterations",
        type=int,
        default=3,
        help="Maximum number of deep-dive iterations (default: 3)",
    )

    parser.add_argument(
        "-c", "--confidence",
        type=float,
        default=0.7,
        help="Minimum confidence threshold (0-1, default: 0.7)",
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="Output file path for the report (default: outputs/<timestamp>.md)",
    )

    parser.add_argument(
        "-m", "--model",
        type=str,
        default=None,
        help="Claude model to use (default: claude-sonnet-4-20250514)",
    )

    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Don't save the report to a file",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output state as JSON instead of markdown report",
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output",
    )

    return parser.parse_args()


def load_hypothesis(hypothesis_arg: str) -> str:
    """Load hypothesis from argument (text or file path).

    Args:
        hypothesis_arg: Either a hypothesis string or path to a file.

    Returns:
        The hypothesis text.
    """
    # Check if it's a file path
    path = Path(hypothesis_arg)
    if path.exists() and path.is_file():
        console.print(f"[dim]Loading hypothesis from: {path}[/dim]")
        return path.read_text().strip()

    # Otherwise, treat as direct text
    return hypothesis_arg.strip()


def save_report(report: str, output_path: str | None) -> str:
    """Save the report to a file.

    Args:
        report: The markdown report content.
        output_path: Optional custom output path.

    Returns:
        The path where the report was saved.
    """
    # Ensure outputs directory exists
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)

    # Determine output path
    if output_path:
        path = Path(output_path)
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = outputs_dir / f"validation_{timestamp}.md"

    # Save the report
    path.write_text(report)

    return str(path)


async def async_main(args: argparse.Namespace) -> int:
    """Async main function.

    Args:
        args: Parsed command line arguments.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    # Check for API key
    if not os.getenv("ANTHROPIC_API_KEY"):
        console.print(
            "[red]Error: ANTHROPIC_API_KEY environment variable not set.[/red]\n"
            "Set it in your environment or create a .env file."
        )
        return 1

    # Load hypothesis
    try:
        hypothesis = load_hypothesis(args.hypothesis)
    except Exception as e:
        console.print(f"[red]Error loading hypothesis: {e}[/red]")
        return 1

    if not hypothesis:
        console.print("[red]Error: Hypothesis is empty.[/red]")
        return 1

    # Validate confidence range
    if not (0 <= args.confidence <= 1):
        console.print("[red]Error: Confidence must be between 0 and 1.[/red]")
        return 1

    # Create validator
    validator = HypothesisValidator(
        max_iterations=args.max_iterations,
        confidence_threshold=args.confidence,
        model=args.model,
    )

    # Run validation
    try:
        report, state = await validator.run(hypothesis)
    except Exception as e:
        console.print(f"[red]Validation failed: {e}[/red]")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

    # Output results
    if args.json:
        # Output state as JSON
        console.print(state.to_json())
    else:
        # Output/save markdown report
        if not args.no_save:
            try:
                saved_path = save_report(report, args.output)
                console.print(f"\n[green]Report saved to: {saved_path}[/green]")
            except Exception as e:
                console.print(f"[yellow]Warning: Could not save report: {e}[/yellow]")

        # Always print report summary
        console.print("\n[bold]Report Preview:[/bold]")
        # Show first 50 lines
        lines = report.split("\n")[:50]
        console.print("\n".join(lines))
        if len(report.split("\n")) > 50:
            console.print("[dim]... (truncated, see full report in file)[/dim]")

    return 0


def main() -> None:
    """Main entry point."""
    args = parse_args()

    # Set up logging if verbose
    if args.verbose:
        import logging
        logging.basicConfig(level=logging.DEBUG)

    # Run async main
    exit_code = asyncio.run(async_main(args))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()

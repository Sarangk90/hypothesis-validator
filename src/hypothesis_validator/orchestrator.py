"""Main orchestrator for hypothesis validation."""

from datetime import datetime
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from hypothesis_validator.state import ValidationState, Verdict
from hypothesis_validator.agents import (
    MarketValidator,
    TechnicalValidator,
    FinancialValidator,
    CompetitiveValidator,
    DevilsAdvocate,
)
from hypothesis_validator.hooks import get_quality_hooks
from hypothesis_validator.report import ReportGenerator


console = Console()


class HypothesisValidator:
    """Main orchestrator for multi-agent hypothesis validation.

    Coordinates the validation flow across all dimensions, manages
    deep dive iterations, calculates verdicts, and generates reports.
    """

    def __init__(
        self,
        hypothesis: str | None = None,
        max_iterations: int = 3,
        confidence_threshold: float = 0.7,
        model: str | None = None,
    ):
        """Initialize the hypothesis validator.

        Args:
            hypothesis: Optional hypothesis to validate (can also be passed to run()).
            max_iterations: Maximum number of deep dive iterations.
            confidence_threshold: Minimum confidence before stopping iterations.
            model: Optional model override for all agents.
        """
        self.hypothesis = hypothesis
        self.max_iterations = max_iterations
        self.confidence_threshold = confidence_threshold
        self.model = model
        self.hooks = get_quality_hooks()

    async def run(self, hypothesis: str | None = None) -> tuple[str, ValidationState]:
        """Run the complete hypothesis validation flow.

        Args:
            hypothesis: The hypothesis to validate. If not provided, uses
                       the hypothesis passed to the constructor.

        Returns:
            Tuple of (markdown_report, ValidationState).

        Raises:
            ValueError: If no hypothesis is provided.
        """
        # Use provided hypothesis or fall back to constructor hypothesis
        final_hypothesis = hypothesis or self.hypothesis
        if not final_hypothesis:
            raise ValueError(
                "No hypothesis provided. Pass hypothesis to run() or to the constructor."
            )

        # Initialize state
        state = ValidationState(
            hypothesis=final_hypothesis,
            max_iterations=self.max_iterations,
        )

        console.print(Panel(
            f"[bold]Hypothesis to Validate:[/bold]\n\n{final_hypothesis}",
            title="🔬 Hypothesis Validator",
            border_style="blue",
        ))

        # Phase 1: Initial sweep (all agents except devil's advocate)
        await self._run_initial_sweep(state)

        # Phase 2: Deep dives on low-confidence areas
        await self._run_deep_dives(state)

        # Phase 3: Devil's advocate (runs last with all findings)
        await self._run_devil_advocate(state)

        # Calculate verdict
        state.verdict = self._calculate_verdict(state)
        state.completed_at = datetime.now()

        # Display summary
        self._display_summary(state)

        # Generate report
        report_generator = ReportGenerator()
        report = await report_generator.generate(state)

        return report, state

    async def _run_initial_sweep(self, state: ValidationState) -> None:
        """Run the initial sweep of all validators (except devil's advocate).

        Args:
            state: The validation state to update.
        """
        console.print("\n[bold cyan]═══ Phase 1: Initial Sweep ═══[/bold cyan]\n")

        # Create agents
        agents = [
            MarketValidator(state, hooks=self.hooks, model=self.model),
            TechnicalValidator(state, hooks=self.hooks, model=self.model),
            FinancialValidator(state, hooks=self.hooks, model=self.model),
            CompetitiveValidator(state, hooks=self.hooks, model=self.model),
        ]

        # Run each agent
        for agent in agents:
            try:
                await agent.run()
            except Exception as e:
                console.print(f"[red]Error in {agent.get_dimension()}: {e}[/red]")
                # Continue with other agents

    async def _run_deep_dives(self, state: ValidationState) -> None:
        """Run deep dive iterations on low-confidence dimensions.

        Args:
            state: The validation state to update.
        """
        agent_map = {
            "market": MarketValidator,
            "technical": TechnicalValidator,
            "financial": FinancialValidator,
            "competitive": CompetitiveValidator,
        }

        while state.should_continue_iteration():
            state.iteration += 1
            console.print(
                f"\n[bold yellow]═══ Deep Dive Iteration {state.iteration}/{state.max_iterations} ═══[/bold yellow]\n"
            )

            # Find lowest confidence dimension
            dimension = state.lowest_confidence_dimension()
            if dimension is None:
                break

            score = state.scores.get(dimension)
            if score is None or score.confidence >= self.confidence_threshold:
                break

            console.print(
                f"[yellow]Focusing on {dimension.upper()} "
                f"(confidence: {score.confidence:.0%})[/yellow]"
            )

            # Get unresolved gaps for this dimension
            gaps = [
                gap for gap in state.unresolved_gaps()
                if gap.dimension == dimension
            ]

            deep_dive_context = ""
            if gaps:
                deep_dive_context = "Gaps to investigate:\n"
                for gap in gaps[:5]:  # Top 5 gaps
                    deep_dive_context += f"- [{gap.priority}] {gap.description}\n"
                    if gap.suggested_queries:
                        deep_dive_context += f"  Suggested queries: {', '.join(gap.suggested_queries[:3])}\n"

            # Run the agent for this dimension
            agent_class = agent_map.get(dimension)
            if agent_class:
                agent = agent_class(state, hooks=self.hooks, model=self.model)
                try:
                    await agent.run(deep_dive_context=deep_dive_context)
                except Exception as e:
                    console.print(f"[red]Error in deep dive for {dimension}: {e}[/red]")

    async def _run_devil_advocate(self, state: ValidationState) -> None:
        """Run the devil's advocate analysis.

        Args:
            state: The validation state to update.
        """
        console.print("\n[bold red]═══ Devil's Advocate Analysis ═══[/bold red]\n")

        devil = DevilsAdvocate(state, hooks=self.hooks, model=self.model)
        try:
            await devil.run()
        except Exception as e:
            console.print(f"[red]Error in devil's advocate: {e}[/red]")

    def _calculate_verdict(self, state: ValidationState) -> Verdict:
        """Calculate the final verdict based on weighted scores.

        Args:
            state: The validation state with all scores.

        Returns:
            The calculated Verdict.
        """
        weighted = state.weighted_score()
        devil_score = state.scores.get("devil_advocate")
        devil_raw = devil_score.score if devil_score else 5.0

        # Count unresolved gaps
        unresolved_count = len(state.unresolved_gaps())
        has_many_gaps = unresolved_count >= 5

        console.print(f"\n[dim]Verdict calculation:[/dim]")
        console.print(f"[dim]  Weighted score: {weighted:.2f}[/dim]")
        console.print(f"[dim]  Devil's advocate score: {devil_raw:.1f}[/dim]")
        console.print(f"[dim]  Unresolved gaps: {unresolved_count}[/dim]")

        # Verdict logic
        if weighted >= 7.0 and devil_raw <= 4.0:
            return Verdict.STRONG_GO
        elif weighted >= 6.0 and devil_raw <= 6.0:
            return Verdict.CONDITIONAL_GO
        elif weighted >= 5.0 or has_many_gaps:
            return Verdict.NEEDS_MORE_DATA
        elif weighted >= 3.5:
            return Verdict.WEAK_NO
        else:
            return Verdict.STRONG_NO

    def _display_summary(self, state: ValidationState) -> None:
        """Display a summary of the validation results.

        Args:
            state: The completed validation state.
        """
        console.print("\n")
        console.print(Panel(
            f"[bold]{state.verdict.display_name if state.verdict else 'Unknown'}[/bold]",
            title="Final Verdict",
            border_style="green" if state.verdict in [Verdict.STRONG_GO, Verdict.CONDITIONAL_GO] else "red",
        ))

        # Create scores table
        table = Table(title="Dimension Scores")
        table.add_column("Dimension", style="cyan")
        table.add_column("Score", justify="right")
        table.add_column("Confidence", justify="right")
        table.add_column("Key Finding")

        for dim_name in ["market", "technical", "financial", "competitive", "devil_advocate"]:
            if dim_name in state.scores:
                score = state.scores[dim_name]
                score_color = (
                    "green" if score.score >= 7
                    else "yellow" if score.score >= 5
                    else "red"
                )
                # For devil's advocate, invert the color logic
                if dim_name == "devil_advocate":
                    score_color = (
                        "green" if score.score <= 4
                        else "yellow" if score.score <= 6
                        else "red"
                    )

                table.add_row(
                    dim_name.replace("_", " ").title(),
                    f"[{score_color}]{score.score:.1f}/10[/{score_color}]",
                    f"{score.confidence:.0%}",
                    score.key_finding[:50] + "..." if len(score.key_finding) > 50 else score.key_finding,
                )

        console.print(table)

        # Summary stats
        console.print(f"\n[bold]Summary:[/bold]")
        console.print(f"  • Weighted Score: {state.weighted_score():.2f}/10")
        console.print(f"  • Total Evidence: {len(state.evidence)}")
        console.print(f"  • Unresolved Gaps: {len(state.unresolved_gaps())}")
        console.print(f"  • Iterations: {state.iteration}")

    async def validate_quick(self, hypothesis: str) -> dict[str, Any]:
        """Run a quick validation and return summary dict.

        Convenience method that returns a dictionary instead of
        the full report and state.

        Args:
            hypothesis: The hypothesis to validate.

        Returns:
            Dictionary with verdict, scores, and key findings.
        """
        report, state = await self.run(hypothesis)

        return {
            "verdict": state.verdict.value if state.verdict else None,
            "verdict_display": state.verdict.display_name if state.verdict else None,
            "weighted_score": round(state.weighted_score(), 2),
            "scores": {
                dim: {
                    "score": score.score,
                    "confidence": score.confidence,
                    "key_finding": score.key_finding,
                }
                for dim, score in state.scores.items()
            },
            "evidence_count": len(state.evidence),
            "unresolved_gaps": len(state.unresolved_gaps()),
            "iterations": state.iteration,
        }

"""Base validator agent class."""

from abc import ABC, abstractmethod
from typing import Any

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, HookMatcher
from rich.console import Console

from hypothesis_validator.state import ValidationState
from hypothesis_validator.tools import (
    create_validator_mcp_server,
    ALL_VALIDATOR_TOOLS,
)


console = Console()


class BaseValidatorAgent(ABC):
    """Abstract base class for all validator agents.

    Provides common functionality for running validation agents with
    custom MCP tools and hooks.
    """

    def __init__(
        self,
        state: ValidationState,
        hooks: dict[str, list[HookMatcher]] | None = None,
        model: str | None = None,
        max_turns: int = 50,
    ):
        """Initialize the validator agent.

        Args:
            state: The shared ValidationState instance.
            hooks: Optional hooks configuration.
            model: Optional model override.
            max_turns: Maximum conversation turns (default 50 to allow thorough research + scoring).
        """
        self.state = state
        self.hooks = hooks
        self.model = model
        self.max_turns = max_turns
        self._mcp_server = create_validator_mcp_server(state)

    @abstractmethod
    def get_dimension(self) -> str:
        """Return the dimension this agent validates.

        Returns:
            The dimension name (e.g., 'market', 'technical').
        """
        pass

    @abstractmethod
    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the prompt for this agent.

        Args:
            deep_dive_context: Optional context about gaps to investigate.

        Returns:
            The complete prompt for the agent.
        """
        pass

    def get_allowed_tools(self) -> list[str]:
        """Get the list of allowed tools for this agent.

        Returns:
            List of tool names the agent can use.
        """
        # Built-in tools for research
        builtin_tools = [
            "WebSearch",
            "WebFetch",
        ]
        # Custom MCP tools for recording findings
        return builtin_tools + ALL_VALIDATOR_TOOLS

    def get_options(self) -> ClaudeAgentOptions:
        """Build ClaudeAgentOptions for this agent.

        Returns:
            Configured ClaudeAgentOptions.
        """
        options = ClaudeAgentOptions(
            allowed_tools=self.get_allowed_tools(),
            mcp_servers={"hypothesis-validator": self._mcp_server},
            permission_mode="acceptEdits",
            max_turns=self.max_turns,
            hooks=self.hooks,
        )

        if self.model:
            options.model = self.model

        return options

    async def run(self, deep_dive_context: str | None = None) -> None:
        """Run the validation agent.

        Args:
            deep_dive_context: Optional context about specific gaps to investigate.
        """
        dimension = self.get_dimension()
        prompt = self.get_prompt(deep_dive_context)

        console.print(f"\n[bold blue]▶ Starting {dimension.upper()} validation...[/bold blue]")

        if deep_dive_context:
            console.print(f"[dim]  Deep dive focus: {deep_dive_context[:100]}...[/dim]")

        try:
            async with ClaudeSDKClient(options=self.get_options()) as client:
                await client.query(prompt)

                async for message in client.receive_response():
                    # Process messages - look for assistant messages with text
                    await self._process_message(message)

            # Log completion and verify score was recorded
            if dimension in self.state.scores:
                score = self.state.scores[dimension]
                console.print(
                    f"[green]✓ {dimension.upper()} complete: "
                    f"{score.score:.1f}/10 (confidence: {score.confidence:.0%})[/green]"
                )
            else:
                # Agent finished without calling score_dimension - this is an error
                console.print(
                    f"\n[bold red]⚠ WARNING: {dimension.upper()} VALIDATION INCOMPLETE![/bold red]"
                )
                console.print(
                    f"[red]  The agent finished without calling score_dimension.[/red]"
                )
                console.print(
                    f"[red]  Evidence collected: {len([e for e in self.state.evidence if e.dimension == dimension])}[/red]"
                )
                console.print(
                    f"[red]  This dimension will have no score in the final verdict.[/red]\n"
                )

        except Exception as e:
            console.print(f"[red]✗ {dimension.upper()} failed: {e}[/red]")
            raise

    async def _process_message(self, message: Any) -> None:
        """Process a message from the agent.

        Args:
            message: The message to process.
        """
        # Import here to avoid circular imports
        from claude_agent_sdk import AssistantMessage, TextBlock, ToolUseBlock

        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    # Log significant text (not tool results)
                    text = block.text.strip()
                    if text and len(text) > 20:
                        # Show abbreviated progress
                        preview = text[:150] + "..." if len(text) > 150 else text
                        console.print(f"[dim]  {preview}[/dim]")

                elif isinstance(block, ToolUseBlock):
                    # Log tool usage
                    tool_name = block.name.split("__")[-1]  # Get short name
                    console.print(f"[cyan]  → Using tool: {tool_name}[/cyan]")

    def get_previous_findings_summary(self) -> str:
        """Get a summary of findings from all scored dimensions.

        Used by Devil's Advocate to attack previous findings.

        Returns:
            Formatted summary of all dimension scores and key findings.
        """
        if not self.state.scores:
            return "No previous findings available."

        summary_parts = []
        for dimension, score in self.state.scores.items():
            if dimension == "devil_advocate":
                continue  # Skip self

            summary_parts.append(f"""
### {dimension.upper()}
- Score: {score.score}/10 (Confidence: {score.confidence:.0%})
- Key Finding: {score.key_finding}
- Risks Identified: {', '.join(score.risks) if score.risks else 'None'}
- Opportunities: {', '.join(score.opportunities) if score.opportunities else 'None'}
- Evidence Count: {score.evidence_count}
""")

        # Add evidence summaries
        evidence_by_dimension: dict[str, list[str]] = {}
        for evidence in self.state.evidence:
            if evidence.dimension not in evidence_by_dimension:
                evidence_by_dimension[evidence.dimension] = []
            support = "supports" if evidence.supports_hypothesis else "refutes"
            evidence_by_dimension[evidence.dimension].append(
                f"  - [{support}] {evidence.claim[:80]}..."
            )

        if evidence_by_dimension:
            summary_parts.append("\n### EVIDENCE SUMMARY")
            for dim, claims in evidence_by_dimension.items():
                summary_parts.append(f"\n**{dim.upper()}:**")
                summary_parts.extend(claims[:5])  # Top 5 per dimension

        return "\n".join(summary_parts)

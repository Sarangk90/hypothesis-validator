"""Report generator for hypothesis validation."""

from datetime import datetime

from claude_agent_sdk import query, ClaudeAgentOptions
from rich.console import Console

from hypothesis_validator.state import ValidationState, Verdict
from hypothesis_validator.prompts.report import get_report_prompt


console = Console()


class ReportGenerator:
    """Generates comprehensive markdown reports from validation state.

    Can generate reports using Claude for narrative synthesis or
    programmatically from the state data.
    """

    def __init__(self, use_claude: bool = True, model: str | None = None):
        """Initialize the report generator.

        Args:
            use_claude: Whether to use Claude for narrative generation.
            model: Optional model override.
        """
        self.use_claude = use_claude
        self.model = model

    async def generate(self, state: ValidationState) -> str:
        """Generate a complete validation report.

        Args:
            state: The completed validation state.

        Returns:
            Markdown-formatted report string.
        """
        console.print("\n[bold magenta]═══ Generating Report ═══[/bold magenta]\n")

        if self.use_claude:
            try:
                return await self._generate_with_claude(state)
            except Exception as e:
                console.print(f"[yellow]Claude report generation failed: {e}[/yellow]")
                console.print("[yellow]Falling back to programmatic report...[/yellow]")

        return self._generate_programmatic(state)

    async def _generate_with_claude(self, state: ValidationState) -> str:
        """Generate report using Claude for narrative synthesis.

        Args:
            state: The validation state.

        Returns:
            Claude-generated markdown report.
        """
        prompt = get_report_prompt(state)

        options = ClaudeAgentOptions(
            max_turns=5,
            permission_mode="acceptEdits",
        )

        if self.model:
            options.model = self.model

        report_parts = []

        async for message in query(prompt=prompt, options=options):
            # Extract text from assistant messages
            from claude_agent_sdk import AssistantMessage, TextBlock

            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        report_parts.append(block.text)

        report = "\n".join(report_parts)

        # Add metadata footer
        report += self._generate_footer(state)

        return report

    def _generate_programmatic(self, state: ValidationState) -> str:
        """Generate report programmatically without Claude.

        Args:
            state: The validation state.

        Returns:
            Programmatically generated markdown report.
        """
        verdict = state.verdict or Verdict.NEEDS_MORE_DATA

        report = f"""# Hypothesis Validation Report

**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

## Executive Summary

{verdict.display_name}

**Hypothesis:** {state.hypothesis}

**Weighted Score:** {state.weighted_score():.2f}/10

---

## Verdict Rationale

{self._get_verdict_rationale(state)}

---

## Dimension Analysis

"""
        # Add each dimension
        for dim_name in ["market", "technical", "financial", "competitive", "devil_advocate"]:
            if dim_name in state.scores:
                score = state.scores[dim_name]
                dim_title = dim_name.replace("_", " ").title()

                report += f"""### {dim_title}

- **Score:** {score.score:.1f}/10
- **Confidence:** {score.confidence:.0%}
- **Key Finding:** {score.key_finding}
- **Evidence Count:** {score.evidence_count}

**Risks:**
"""
                for risk in score.risks:
                    report += f"- {risk}\n"

                report += "\n**Opportunities:**\n"
                for opp in score.opportunities:
                    report += f"- {opp}\n"

                report += "\n---\n\n"

        # Risk Matrix
        report += self._generate_risk_matrix(state)

        # Confidence Gaps
        report += self._generate_gaps_section(state)

        # Recommended Next Steps
        report += self._generate_next_steps(state)

        # Kill Criteria
        report += self._generate_kill_criteria(state)

        # Appendix: Sources
        report += self._generate_sources_appendix(state)

        # Footer
        report += self._generate_footer(state)

        return report

    def _get_verdict_rationale(self, state: ValidationState) -> str:
        """Generate verdict rationale text.

        Args:
            state: The validation state.

        Returns:
            Rationale text.
        """
        verdict = state.verdict
        weighted = state.weighted_score()
        devil_score = state.scores.get("devil_advocate")
        devil_raw = devil_score.score if devil_score else 5.0

        rationales = {
            Verdict.STRONG_GO: (
                f"The hypothesis achieved a weighted score of {weighted:.2f}/10, "
                f"exceeding the 7.0 threshold for a strong recommendation. "
                f"The Devil's Advocate analysis found relatively few critical failure modes "
                f"(score: {devil_raw:.1f}/10), indicating robustness against attack. "
                f"Market validation is particularly strong, which carries the highest weight (35%)."
            ),
            Verdict.CONDITIONAL_GO: (
                f"The hypothesis scored {weighted:.2f}/10, meeting the conditional threshold. "
                f"While promising, there are conditions that must be met for success. "
                f"The Devil's Advocate identified some concerns (score: {devil_raw:.1f}/10) "
                f"that should be addressed before full commitment."
            ),
            Verdict.NEEDS_MORE_DATA: (
                f"With a weighted score of {weighted:.2f}/10 and "
                f"{len(state.unresolved_gaps())} unresolved gaps, "
                f"more research is needed before making a decision. "
                f"Key areas require additional investigation to build confidence."
            ),
            Verdict.WEAK_NO: (
                f"The hypothesis scored {weighted:.2f}/10, below the threshold for a positive recommendation. "
                f"While not definitively dead, there are significant concerns that would need "
                f"to be addressed before proceeding."
            ),
            Verdict.STRONG_NO: (
                f"The hypothesis scored only {weighted:.2f}/10, indicating fundamental challenges. "
                f"The evidence strongly suggests this hypothesis is unlikely to succeed. "
                f"Consider pivoting or abandoning this direction."
            ),
        }

        return rationales.get(verdict, "Verdict calculation in progress.")

    def _generate_risk_matrix(self, state: ValidationState) -> str:
        """Generate the risk matrix section.

        Args:
            state: The validation state.

        Returns:
            Markdown risk matrix.
        """
        section = """## Risk Matrix

| Risk | Dimension | Severity | Mitigation |
|------|-----------|----------|------------|
"""
        # Collect all risks from all dimensions
        all_risks = []
        for dim_name, score in state.scores.items():
            for risk in score.risks:
                all_risks.append((risk, dim_name))

        # Take top 7 risks
        for risk, dimension in all_risks[:7]:
            dim_title = dimension.replace("_", " ").title()
            # Estimate severity based on dimension
            severity = "High" if dimension in ["market", "devil_advocate"] else "Medium"
            section += f"| {risk[:50]}{'...' if len(risk) > 50 else ''} | {dim_title} | {severity} | TBD |\n"

        section += "\n---\n\n"
        return section

    def _generate_gaps_section(self, state: ValidationState) -> str:
        """Generate the confidence gaps section.

        Args:
            state: The validation state.

        Returns:
            Markdown gaps section.
        """
        section = """## Confidence Gaps

The following areas could not be fully validated and require additional research:

"""
        unresolved = state.unresolved_gaps()

        if not unresolved:
            section += "*No significant gaps identified.*\n\n"
        else:
            for gap in unresolved:
                priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(gap.priority, "⚪")
                section += f"### {priority_emoji} {gap.description}\n\n"
                section += f"- **Dimension:** {gap.dimension}\n"
                section += f"- **Priority:** {gap.priority.upper()}\n"
                if gap.suggested_queries:
                    section += f"- **Suggested Research:**\n"
                    for query in gap.suggested_queries[:3]:
                        section += f"  - {query}\n"
                section += "\n"

        section += "---\n\n"
        return section

    def _generate_next_steps(self, state: ValidationState) -> str:
        """Generate the recommended next steps section.

        Args:
            state: The validation state.

        Returns:
            Markdown next steps section.
        """
        verdict = state.verdict

        section = """## Recommended Next Steps

"""
        if verdict in [Verdict.STRONG_GO, Verdict.CONDITIONAL_GO]:
            section += """### Week 1: Immediate Actions
- Resolve any high-priority gaps identified above
- Begin initial customer discovery conversations
- Draft product requirements document

### Week 2-4: Validation Sprint
- Build minimal prototype for customer feedback
- Conduct 10+ customer interviews
- Test pricing assumptions

### Month 2-3: MVP Development
- Develop MVP based on validated requirements
- Set up metrics and analytics
- Prepare go-to-market strategy

"""
        elif verdict == Verdict.NEEDS_MORE_DATA:
            section += """### Week 1: Research Sprint
- Focus on resolving high-priority gaps
- Conduct additional competitive analysis
- Validate key assumptions with potential customers

### Week 2-4: Decision Point
- Reassess after gap resolution
- Re-run validation with new data
- Make go/no-go decision

"""
        else:
            section += """### Recommended Actions
- Document learnings from this validation
- Identify potential pivots
- Consider adjacent opportunities
- Share findings with stakeholders

"""

        section += "---\n\n"
        return section

    def _generate_kill_criteria(self, state: ValidationState) -> str:
        """Generate the kill criteria section from Devil's Advocate findings.

        Args:
            state: The validation state.

        Returns:
            Markdown kill criteria section.
        """
        section = """## Kill Criteria

Signals that should trigger abandoning this hypothesis:

"""
        devil_score = state.scores.get("devil_advocate")

        if devil_score and devil_score.risks:
            for i, risk in enumerate(devil_score.risks[:5], 1):
                section += f"{i}. **{risk}** - If this materializes, reconsider viability\n"
        else:
            section += "1. Customer discovery reveals no willingness to pay\n"
            section += "2. Technical feasibility proves worse than expected\n"
            section += "3. Competitor launches similar product with strong traction\n"
            section += "4. Key assumptions are invalidated by market data\n"
            section += "5. Funding/runway becomes insufficient\n"

        section += "\n---\n\n"
        return section

    def _generate_sources_appendix(self, state: ValidationState) -> str:
        """Generate the sources appendix.

        Args:
            state: The validation state.

        Returns:
            Markdown sources appendix.
        """
        section = """## Appendix: Sources

All URLs used as evidence in this validation:

"""
        # Collect unique URLs
        urls_by_type: dict[str, list[str]] = {}
        for evidence in state.evidence:
            source_type = evidence.source_type
            if source_type not in urls_by_type:
                urls_by_type[source_type] = []
            if evidence.source_url not in urls_by_type[source_type]:
                urls_by_type[source_type].append(evidence.source_url)

        for source_type, urls in sorted(urls_by_type.items()):
            section += f"### {source_type.replace('_', ' ').title()}\n\n"
            for url in urls[:10]:  # Limit to 10 per type
                section += f"- {url}\n"
            section += "\n"

        if not urls_by_type:
            section += "*No sources recorded.*\n\n"

        return section

    def _generate_footer(self, state: ValidationState) -> str:
        """Generate the report footer with metadata.

        Args:
            state: The validation state.

        Returns:
            Markdown footer.
        """
        return f"""
---

*Report generated by Hypothesis Validator v0.1.0*

- **Validation Started:** {state.created_at.strftime("%Y-%m-%d %H:%M:%S")}
- **Validation Completed:** {state.completed_at.strftime("%Y-%m-%d %H:%M:%S") if state.completed_at else "In Progress"}
- **Total Iterations:** {state.iteration}
- **Evidence Collected:** {len(state.evidence)}
- **Dimensions Analyzed:** {len(state.scores)}
"""

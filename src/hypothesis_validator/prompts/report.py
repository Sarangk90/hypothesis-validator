"""Report generation prompt."""

from hypothesis_validator.state import ValidationState, Verdict


def get_report_prompt(state: ValidationState) -> str:
    """Generate the report generation prompt.

    Args:
        state: The complete validation state with all findings.

    Returns:
        The complete prompt for report generation.
    """
    # Format dimension scores
    dimension_summary = ""
    for dim_name in ["market", "technical", "financial", "competitive", "devil_advocate"]:
        if dim_name in state.scores:
            score = state.scores[dim_name]
            dimension_summary += f"""
### {dim_name.upper().replace('_', ' ')}
- Score: {score.score}/10 (Confidence: {score.confidence:.0%})
- Key Finding: {score.key_finding}
- Evidence Count: {score.evidence_count}
- Risks: {', '.join(score.risks) if score.risks else 'None identified'}
- Opportunities: {', '.join(score.opportunities) if score.opportunities else 'None identified'}
"""

    # Format evidence summary
    evidence_summary = ""
    for evidence in state.evidence:
        support_text = "✅ Supports" if evidence.supports_hypothesis else "❌ Refutes"
        evidence_summary += f"- [{support_text}] {evidence.claim[:100]}... ({evidence.source_type}, trust: {evidence.trust_score:.1f})\n"

    # Format gaps
    gaps_summary = ""
    for gap in state.gaps:
        status = "✅ Resolved" if gap.resolved else "❌ Unresolved"
        gaps_summary += f"- [{gap.priority.upper()}] {gap.description} ({status})\n"

    # Verdict explanation
    verdict_explanations = {
        Verdict.STRONG_GO: "The hypothesis shows strong evidence across all dimensions with manageable risks.",
        Verdict.CONDITIONAL_GO: "The hypothesis is promising but has conditions that must be met for success.",
        Verdict.NEEDS_MORE_DATA: "There are significant gaps in evidence that need to be resolved before a decision.",
        Verdict.WEAK_NO: "The hypothesis has concerning weaknesses but isn't definitively dead.",
        Verdict.STRONG_NO: "The hypothesis has fundamental flaws that make success very unlikely.",
    }

    verdict = state.verdict or Verdict.NEEDS_MORE_DATA
    verdict_explanation = verdict_explanations.get(verdict, "")

    return f"""Generate a comprehensive validation report for the following hypothesis. Format it as a well-structured markdown document.

## HYPOTHESIS

{state.hypothesis}

## VALIDATION RESULTS

### Overall Metrics
- Weighted Score: {state.weighted_score():.2f}/10
- Verdict: {verdict.display_name}
- Iterations: {state.iteration}
- Total Evidence: {len(state.evidence)}
- Unresolved Gaps: {len(state.unresolved_gaps())}

{dimension_summary}

## ALL EVIDENCE COLLECTED

{evidence_summary if evidence_summary else "No evidence collected."}

## KNOWLEDGE GAPS

{gaps_summary if gaps_summary else "No gaps identified."}

## REPORT STRUCTURE

Generate a report with the following sections:

1. **Executive Summary** (2-3 sentences + verdict badge)
   - What is the hypothesis?
   - What's the verdict and why?

2. **Verdict Rationale**
   - Why this verdict? (Market-first explanation)
   - What were the deciding factors?
   - {verdict_explanation}

3. **Dimension Analysis**
   - For each dimension: score, key finding, top evidence, main risks
   - Use the scores and findings above

4. **Risk Matrix**
   | Risk | Severity | Likelihood | Mitigation |
   Create a table with the top 5-7 risks identified

5. **Confidence Gaps**
   - What couldn't we validate?
   - What additional research is needed?

6. **Recommended Next Steps**
   - Week 1: Immediate actions
   - Week 2-4: Short-term validation
   - Month 2-3: If proceeding, what to build first

7. **Kill Criteria**
   - What signals should trigger abandoning this idea?
   - Use the Devil's Advocate findings

8. **Appendix: Sources**
   - List all URLs used as evidence

Format the report professionally with proper markdown headings, bullet points, and tables where appropriate.
"""

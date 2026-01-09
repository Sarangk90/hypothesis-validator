"""Custom MCP tools for hypothesis validation."""

from datetime import datetime
from typing import Any

from claude_agent_sdk import tool, create_sdk_mcp_server

from hypothesis_validator.state import (
    Evidence,
    DimensionScore,
    Gap,
    ValidationState,
)


def create_validator_tools(state: ValidationState):
    """Create MCP tools that operate on a shared ValidationState.

    Args:
        state: The ValidationState instance to operate on.

    Returns:
        List of tool functions created with @tool decorator.
    """

    @tool(
        "record_evidence",
        """Record a piece of evidence with source URL. EVERY claim must use this tool.

IMPORTANT PARAMETER REQUIREMENTS:
- source_type MUST be EXACTLY one of: research_report, news, forum, company_blog, government, analyst, github, job_posting
- trust_score MUST be 0.0-1.0 (NOT 1-10). Examples: 0.9=highly trusted, 0.7=moderately trusted, 0.5=somewhat trusted, 0.3=low trust
- quote must be max 200 characters (truncate if longer)
- source_url must be a valid URL starting with http:// or https://""",
        {
            "claim": str,
            "source_url": str,
            "source_type": str,
            "trust_score": float,
            "supports_hypothesis": bool,
            "dimension": str,
            "quote": str,
        },
    )
    async def record_evidence(args: dict[str, Any]) -> dict[str, Any]:
        """Record a piece of evidence supporting or refuting the hypothesis.

        Args:
            args: Dictionary with claim, source_url, source_type, trust_score,
                  supports_hypothesis, dimension, and optional quote.

        Returns:
            Confirmation message with evidence ID.
        """
        try:
            evidence = Evidence(
                claim=args["claim"],
                source_url=args["source_url"],
                source_type=args["source_type"],
                trust_score=args["trust_score"],
                supports_hypothesis=args["supports_hypothesis"],
                dimension=args["dimension"],
                quote=args.get("quote"),
                extracted_at=datetime.now(),
            )
            state.add_evidence(evidence)

            support_text = "supports" if evidence.supports_hypothesis else "refutes"
            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"✓ Evidence recorded for {evidence.dimension} dimension. "
                            f"Claim {support_text} hypothesis with trust score {evidence.trust_score:.2f}. "
                            f"Total evidence count: {len(state.evidence)}"
                        ),
                    }
                ]
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"✗ Failed to record evidence: {str(e)}"}],
                "isError": True,
            }

    @tool(
        "score_dimension",
        """Submit your FINAL score for a validation dimension. YOU MUST CALL THIS before finishing.

IMPORTANT PARAMETER REQUIREMENTS:
- dimension: market, technical, financial, competitive, or devil_advocate
- score: 1.0-10.0 (be conservative: 7=strong evidence, 8+=needs multiple sources)
- confidence: 0.0-1.0 (how confident are you in this score based on evidence quality)
- key_finding: One sentence summary of the most important finding
- risks: Comma-separated list of risks identified
- opportunities: Comma-separated list of opportunities identified
- evidence_count: Number of pieces of evidence you recorded""",
        {
            "dimension": str,
            "score": float,
            "confidence": float,
            "key_finding": str,
            "risks": str,  # Comma-separated
            "opportunities": str,  # Comma-separated
            "evidence_count": int,
        },
    )
    async def score_dimension(args: dict[str, Any]) -> dict[str, Any]:
        """Submit the final score for a validation dimension.

        Args:
            args: Dictionary with dimension, score (1-10), confidence (0-1),
                  key_finding, risks (comma-separated), opportunities (comma-separated),
                  and evidence_count.

        Returns:
            Confirmation message with score summary.
        """
        try:
            # Parse risks and opportunities from comma-separated strings
            risks = [r.strip() for r in args.get("risks", "").split(",") if r.strip()]
            opportunities = [
                o.strip() for o in args.get("opportunities", "").split(",") if o.strip()
            ]

            dimension_score = DimensionScore(
                dimension=args["dimension"],
                score=args["score"],
                confidence=args["confidence"],
                evidence_count=args["evidence_count"],
                key_finding=args["key_finding"],
                risks=risks,
                opportunities=opportunities,
            )
            state.set_score(dimension_score)

            confidence_text = (
                "high" if dimension_score.confidence >= 0.8
                else "medium" if dimension_score.confidence >= 0.6
                else "low"
            )

            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"✓ {args['dimension'].upper()} dimension scored: "
                            f"{dimension_score.score:.1f}/10 "
                            f"(confidence: {confidence_text}, {dimension_score.confidence:.0%}). "
                            f"Based on {dimension_score.evidence_count} pieces of evidence. "
                            f"Risks: {len(risks)}, Opportunities: {len(opportunities)}"
                        ),
                    }
                ]
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"✗ Failed to score dimension: {str(e)}"}],
                "isError": True,
            }

    @tool(
        "identify_gap",
        """Flag an area that needs more investigation. Use for missing information.

IMPORTANT PARAMETER REQUIREMENTS:
- priority MUST be EXACTLY one of: high, medium, low
- suggested_queries: Comma-separated search queries to investigate this gap""",
        {
            "description": str,
            "dimension": str,
            "priority": str,
            "suggested_queries": str,  # Comma-separated
        },
    )
    async def identify_gap(args: dict[str, Any]) -> dict[str, Any]:
        """Identify a knowledge gap that needs further investigation.

        Args:
            args: Dictionary with description, dimension, priority (high/medium/low),
                  and suggested_queries (comma-separated search queries).

        Returns:
            Confirmation message about the gap.
        """
        try:
            suggested_queries = [
                q.strip() for q in args.get("suggested_queries", "").split(",") if q.strip()
            ]

            gap = Gap(
                description=args["description"],
                dimension=args["dimension"],
                priority=args["priority"],
                suggested_queries=suggested_queries,
            )
            state.add_gap(gap)

            priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(
                gap.priority, "⚪"
            )

            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"{priority_emoji} Gap identified in {gap.dimension}: "
                            f"{gap.description[:100]}... "
                            f"({len(suggested_queries)} suggested queries). "
                            f"Total unresolved gaps: {len(state.unresolved_gaps())}"
                        ),
                    }
                ]
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"✗ Failed to identify gap: {str(e)}"}],
                "isError": True,
            }

    @tool(
        "request_deep_dive",
        "Request the orchestrator to investigate a topic more deeply.",
        {
            "topic": str,
            "dimension": str,
            "specific_questions": str,  # Comma-separated
            "reason": str,
        },
    )
    async def request_deep_dive(args: dict[str, Any]) -> dict[str, Any]:
        """Request a deep dive investigation on a specific topic.

        This signals to the orchestrator that more investigation is needed.
        The request is logged and will be picked up in the next iteration.

        Args:
            args: Dictionary with topic, dimension, specific_questions (comma-separated),
                  and reason for the deep dive.

        Returns:
            Confirmation that the request was logged.
        """
        try:
            specific_questions = [
                q.strip() for q in args.get("specific_questions", "").split(",") if q.strip()
            ]

            # Create a high-priority gap for this deep dive request
            gap = Gap(
                description=f"Deep dive requested: {args['topic']}",
                dimension=args["dimension"],
                priority="high",
                suggested_queries=specific_questions,
            )
            state.add_gap(gap)

            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"📋 Deep dive request logged for {args['dimension']}: "
                            f"'{args['topic']}'. "
                            f"Reason: {args['reason'][:100]}... "
                            f"Questions to investigate: {len(specific_questions)}"
                        ),
                    }
                ]
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"✗ Failed to request deep dive: {str(e)}"}],
                "isError": True,
            }

    return [record_evidence, score_dimension, identify_gap, request_deep_dive]


def create_validator_mcp_server(state: ValidationState):
    """Create an MCP server with all hypothesis validation tools.

    Args:
        state: The ValidationState instance for tools to operate on.

    Returns:
        McpSdkServerConfig that can be passed to ClaudeAgentOptions.mcp_servers.
    """
    tools = create_validator_tools(state)
    return create_sdk_mcp_server(
        name="hypothesis-validator",
        version="1.0.0",
        tools=tools,
    )


# Tool name constants for easy reference
TOOL_RECORD_EVIDENCE = "mcp__hypothesis-validator__record_evidence"
TOOL_SCORE_DIMENSION = "mcp__hypothesis-validator__score_dimension"
TOOL_IDENTIFY_GAP = "mcp__hypothesis-validator__identify_gap"
TOOL_REQUEST_DEEP_DIVE = "mcp__hypothesis-validator__request_deep_dive"

ALL_VALIDATOR_TOOLS = [
    TOOL_RECORD_EVIDENCE,
    TOOL_SCORE_DIMENSION,
    TOOL_IDENTIFY_GAP,
    TOOL_REQUEST_DEEP_DIVE,
]

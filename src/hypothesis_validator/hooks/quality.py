"""Quality validation hooks for hypothesis validation.

These hooks run before tool execution to validate inputs and ensure
quality standards are met.
"""

import re
import logging
from typing import Any

from claude_agent_sdk import HookMatcher, HookContext
from rich.console import Console

from hypothesis_validator.tools import (
    TOOL_RECORD_EVIDENCE,
    TOOL_SCORE_DIMENSION,
)


# Set up logging for tool usage
logger = logging.getLogger("hypothesis_validator.hooks")
console = Console()


async def validate_evidence_has_source(
    input_data: dict[str, Any],
    tool_use_id: str | None,
    context: HookContext,
) -> dict[str, Any]:
    """Validate that evidence has a valid source URL.

    This hook runs before record_evidence tool calls to ensure every
    piece of evidence has a properly formatted URL.

    Args:
        input_data: The tool input data.
        tool_use_id: Optional tool use identifier.
        context: Hook context.

    Returns:
        Empty dict to allow, or hookSpecificOutput with deny to block.
    """
    # Only validate record_evidence calls
    if input_data.get("tool_name") != TOOL_RECORD_EVIDENCE:
        return {}

    tool_input = input_data.get("tool_input", {})
    source_url = tool_input.get("source_url", "")

    # URL validation pattern
    url_pattern = r"^https?://[^\s/$.?#].[^\s]*$"

    if not source_url:
        logger.warning("Evidence rejected: missing source_url")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    "Evidence MUST have a source_url. Every claim needs a valid URL "
                    "to support it. Please search for a source and try again."
                ),
            }
        }

    if not re.match(url_pattern, source_url):
        logger.warning(f"Evidence rejected: invalid URL format - {source_url}")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"Invalid source_url format: '{source_url}'. "
                    "URL must start with http:// or https:// and be a valid URL. "
                    "Please provide a valid source URL."
                ),
            }
        }

    # Validate source_type
    valid_source_types = [
        "research_report",
        "news",
        "forum",
        "company_blog",
        "government",
        "analyst",
        "github",
        "job_posting",
    ]
    source_type = tool_input.get("source_type", "")
    if source_type not in valid_source_types:
        console.print(f"[red]✗ Evidence rejected: invalid source_type '{source_type}'[/red]")
        console.print(f"[yellow]  Valid source_types: {', '.join(valid_source_types)}[/yellow]")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"INVALID source_type='{source_type}'. "
                    f"You MUST use EXACTLY one of these values: {', '.join(valid_source_types)}. "
                    f"For example, use 'news' for news articles, 'analyst' for analyst reports, "
                    f"'research_report' for research, 'github' for GitHub repos."
                ),
            }
        }

    # Validate trust_score
    trust_score = tool_input.get("trust_score")
    if trust_score is not None:
        try:
            trust_score_val = float(trust_score)
            if not (0.0 <= trust_score_val <= 1.0):
                raise ValueError("out of range")
        except (ValueError, TypeError):
            console.print(f"[red]✗ Evidence rejected: invalid trust_score '{trust_score}'[/red]")
            console.print(f"[yellow]  trust_score must be 0.0-1.0, NOT 1-10![/yellow]")
            console.print(f"[yellow]  Examples: 0.9=high trust, 0.7=moderate, 0.5=low, 0.3=very low[/yellow]")
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"INVALID trust_score={trust_score}. "
                        f"trust_score must be between 0.0 and 1.0 (NOT 1-10!). "
                        f"Use values like: 0.9 for highly trusted sources, 0.7 for moderately trusted, "
                        f"0.5 for somewhat trusted, 0.3 for low trust sources."
                    ),
                }
            }

    # All validations passed
    claim_preview = tool_input.get('claim', '')[:50]
    console.print(f"[green]✓ Evidence recorded: {claim_preview}...[/green]")
    logger.info(f"Evidence validated: {claim_preview}...")
    return {}


async def validate_score_bounds(
    input_data: dict[str, Any],
    tool_use_id: str | None,
    context: HookContext,
) -> dict[str, Any]:
    """Validate that dimension scores are within bounds.

    This hook runs before score_dimension tool calls to ensure
    scores and confidence values are in valid ranges.

    Args:
        input_data: The tool input data.
        tool_use_id: Optional tool use identifier.
        context: Hook context.

    Returns:
        Empty dict to allow, or hookSpecificOutput with deny to block.
    """
    # Only validate score_dimension calls
    if input_data.get("tool_name") != TOOL_SCORE_DIMENSION:
        return {}

    tool_input = input_data.get("tool_input", {})

    # Validate score (1-10)
    score = tool_input.get("score")
    if score is not None:
        try:
            score = float(score)
            if not (1.0 <= score <= 10.0):
                logger.warning(f"Score rejected: out of range - {score}")
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": (
                            f"Score {score} is out of range. "
                            "Score must be between 1.0 and 10.0."
                        ),
                    }
                }
        except (ValueError, TypeError):
            logger.warning(f"Score rejected: invalid value - {score}")
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"Invalid score value: '{score}'. "
                        "Score must be a number between 1.0 and 10.0."
                    ),
                }
            }

    # Validate confidence (0-1)
    confidence = tool_input.get("confidence")
    if confidence is not None:
        try:
            confidence = float(confidence)
            if not (0.0 <= confidence <= 1.0):
                logger.warning(f"Score rejected: confidence out of range - {confidence}")
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": (
                            f"Confidence {confidence} is out of range. "
                            "Confidence must be between 0.0 and 1.0."
                        ),
                    }
                }
        except (ValueError, TypeError):
            logger.warning(f"Score rejected: invalid confidence - {confidence}")
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"Invalid confidence value: '{confidence}'. "
                        "Confidence must be a number between 0.0 and 1.0."
                    ),
                }
            }

    # Validate dimension name
    valid_dimensions = ["market", "technical", "financial", "competitive", "devil_advocate"]
    dimension = tool_input.get("dimension", "")
    if dimension not in valid_dimensions:
        console.print(f"[red]✗ Score rejected: invalid dimension '{dimension}'[/red]")
        console.print(f"[yellow]  Valid dimensions: {', '.join(valid_dimensions)}[/yellow]")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"Invalid dimension: '{dimension}'. "
                    f"Must be one of: {', '.join(valid_dimensions)}"
                ),
            }
        }

    console.print(f"[green]✓ Score submitted: {dimension} = {score}/10 (confidence: {confidence})[/green]")
    logger.info(f"Score validated: {dimension} = {score} (confidence: {confidence})")
    return {}


async def log_all_tool_usage(
    input_data: dict[str, Any],
    tool_use_id: str | None,
    context: HookContext,
) -> dict[str, Any]:
    """Log all tool usage for debugging.

    This hook runs before all tool calls to log what tools
    are being used and with what inputs.

    Args:
        input_data: The tool input data.
        tool_use_id: Optional tool use identifier.
        context: Hook context.

    Returns:
        Empty dict (never blocks).
    """
    tool_name = input_data.get("tool_name", "unknown")
    tool_input = input_data.get("tool_input", {})

    # Log at debug level
    logger.debug(
        f"Tool call: {tool_name} | "
        f"ID: {tool_use_id} | "
        f"Input keys: {list(tool_input.keys())}"
    )

    # For our custom tools, log more details at info level
    if "hypothesis-validator" in tool_name:
        short_name = tool_name.split("__")[-1]
        logger.info(f"Validator tool: {short_name}")

    # Never block
    return {}


def get_quality_hooks() -> dict[str, list[HookMatcher]]:
    """Get the quality validation hooks configuration.

    Returns:
        Dictionary of hook events to HookMatcher lists.
    """
    return {
        "PreToolUse": [
            # Validate evidence sources (applies to record_evidence)
            HookMatcher(
                matcher=TOOL_RECORD_EVIDENCE,
                hooks=[validate_evidence_has_source],
                timeout=30,
            ),
            # Validate score bounds (applies to score_dimension)
            HookMatcher(
                matcher=TOOL_SCORE_DIMENSION,
                hooks=[validate_score_bounds],
                timeout=30,
            ),
            # Log all tool usage (applies to all tools)
            HookMatcher(
                hooks=[log_all_tool_usage],
                timeout=10,
            ),
        ],
    }

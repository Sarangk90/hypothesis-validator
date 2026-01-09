"""Pydantic models for hypothesis validation state."""

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Evidence(BaseModel):
    """A piece of evidence supporting or refuting the hypothesis."""

    claim: str = Field(..., description="The claim being made")
    source_url: str = Field(..., description="URL of the source (must be valid)")
    source_type: Literal[
        "research_report",
        "news",
        "forum",
        "company_blog",
        "government",
        "analyst",
        "github",
        "job_posting",
    ] = Field(..., description="Type of source")
    trust_score: float = Field(..., ge=0.0, le=1.0, description="Trust score 0.0-1.0")
    extracted_at: datetime = Field(default_factory=datetime.now)
    supports_hypothesis: bool = Field(..., description="Whether this evidence supports the hypothesis")
    dimension: str = Field(..., description="Which dimension this evidence relates to")
    quote: str | None = Field(None, max_length=200, description="Optional quote (max 200 chars)")

    @field_validator("source_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate that source_url is a valid URL."""
        import re

        pattern = r"^https?://[^\s/$.?#].[^\s]*$"
        if not re.match(pattern, v):
            raise ValueError(f"Invalid URL format: {v}")
        return v


class DimensionScore(BaseModel):
    """Score for a validation dimension."""

    dimension: str = Field(..., description="Name of the dimension")
    score: float = Field(..., ge=1.0, le=10.0, description="Score from 1.0 to 10.0")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in score 0.0-1.0")
    evidence_count: int = Field(..., ge=0, description="Number of evidence pieces collected")
    key_finding: str = Field(..., description="Main finding for this dimension")
    risks: list[str] = Field(default_factory=list, description="Identified risks")
    opportunities: list[str] = Field(default_factory=list, description="Identified opportunities")
    gaps_identified: list[str] = Field(default_factory=list, description="Knowledge gaps found")


class Gap(BaseModel):
    """A knowledge gap that needs investigation."""

    description: str = Field(..., description="Description of the gap")
    dimension: str = Field(..., description="Which dimension this gap relates to")
    priority: Literal["high", "medium", "low"] = Field(..., description="Priority level")
    suggested_queries: list[str] = Field(
        default_factory=list, description="Suggested search queries to resolve"
    )
    resolved: bool = Field(False, description="Whether this gap has been resolved")


class Verdict(str, Enum):
    """Final verdict for the hypothesis."""

    STRONG_GO = "strong_go"
    CONDITIONAL_GO = "conditional_go"
    NEEDS_MORE_DATA = "needs_more_data"
    WEAK_NO = "weak_no"
    STRONG_NO = "strong_no"

    @property
    def display_name(self) -> str:
        """Human-readable name for the verdict."""
        names = {
            Verdict.STRONG_GO: "🟢 STRONG GO",
            Verdict.CONDITIONAL_GO: "🟡 CONDITIONAL GO",
            Verdict.NEEDS_MORE_DATA: "🟠 NEEDS MORE DATA",
            Verdict.WEAK_NO: "🔴 WEAK NO",
            Verdict.STRONG_NO: "⛔ STRONG NO",
        }
        return names[self]


class ValidationState(BaseModel):
    """Main state container for hypothesis validation."""

    hypothesis: str = Field(..., description="The hypothesis being validated")
    hypothesis_structured: dict | None = Field(
        None, description="Parsed/structured hypothesis"
    )
    scores: dict[str, DimensionScore] = Field(
        default_factory=dict, description="Scores by dimension"
    )
    evidence: list[Evidence] = Field(
        default_factory=list, description="All collected evidence"
    )
    gaps: list[Gap] = Field(default_factory=list, description="Knowledge gaps")
    iteration: int = Field(0, description="Current iteration number")
    max_iterations: int = Field(3, description="Maximum iterations allowed")
    verdict: Verdict | None = Field(None, description="Final verdict")
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime | None = Field(None, description="When validation completed")

    # Dimension weights for scoring
    DIMENSION_WEIGHTS: dict[str, float] = {
        "market": 0.35,
        "technical": 0.20,
        "financial": 0.15,
        "competitive": 0.15,
        "devil_advocate": 0.15,  # INVERTED - high score = bad
    }

    def lowest_confidence_dimension(self) -> str | None:
        """Returns the dimension with the lowest confidence score.

        Returns:
            The name of the dimension with lowest confidence, or None if no scores.
        """
        if not self.scores:
            return None

        # Exclude devil_advocate from deep dives
        eligible = {
            k: v for k, v in self.scores.items() if k != "devil_advocate"
        }

        if not eligible:
            return None

        return min(eligible, key=lambda k: eligible[k].confidence)

    def weighted_score(self) -> float:
        """Calculate weighted average score across all dimensions.

        Note: devil_advocate score is INVERTED (10 - score) because
        high devil's advocate score = many failure modes = bad.

        Returns:
            Weighted average score (0-10 scale).
        """
        if not self.scores:
            return 0.0

        total_weight = 0.0
        weighted_sum = 0.0

        for dimension, weight in self.DIMENSION_WEIGHTS.items():
            if dimension in self.scores:
                score = self.scores[dimension].score
                # Invert devil's advocate score
                if dimension == "devil_advocate":
                    score = 10.0 - score
                weighted_sum += score * weight
                total_weight += weight

        if total_weight == 0:
            return 0.0

        return weighted_sum / total_weight

    def unresolved_gaps(self) -> list[Gap]:
        """Get all unresolved knowledge gaps.

        Returns:
            List of gaps where resolved=False.
        """
        return [gap for gap in self.gaps if not gap.resolved]

    def should_continue_iteration(self) -> bool:
        """Determine if another iteration of deep dives is needed.

        Returns:
            True if iteration < max AND any confidence < 0.7.
        """
        if self.iteration >= self.max_iterations:
            return False

        # Check if any dimension (except devil's advocate) has low confidence
        for dimension, score in self.scores.items():
            if dimension != "devil_advocate" and score.confidence < 0.7:
                return True

        return False

    def get_evidence_for_dimension(self, dimension: str) -> list[Evidence]:
        """Get all evidence for a specific dimension.

        Args:
            dimension: The dimension name.

        Returns:
            List of evidence for that dimension.
        """
        return [e for e in self.evidence if e.dimension == dimension]

    def add_evidence(self, evidence: Evidence) -> None:
        """Add a piece of evidence to the state."""
        self.evidence.append(evidence)

    def set_score(self, score: DimensionScore) -> None:
        """Set/update a dimension score."""
        self.scores[score.dimension] = score

    def add_gap(self, gap: Gap) -> None:
        """Add a knowledge gap."""
        self.gaps.append(gap)

    def resolve_gap(self, description: str) -> bool:
        """Mark a gap as resolved by its description.

        Args:
            description: The gap description to match.

        Returns:
            True if a gap was found and resolved.
        """
        for gap in self.gaps:
            if gap.description == description:
                gap.resolved = True
                return True
        return False

    def to_json(self) -> str:
        """Serialize state to JSON string."""
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "ValidationState":
        """Deserialize state from JSON string."""
        return cls.model_validate_json(json_str)

    def summary(self) -> dict:
        """Get a summary of the current state.

        Returns:
            Dictionary with key metrics.
        """
        return {
            "hypothesis": self.hypothesis[:100] + "..." if len(self.hypothesis) > 100 else self.hypothesis,
            "iteration": self.iteration,
            "dimensions_scored": len(self.scores),
            "total_evidence": len(self.evidence),
            "unresolved_gaps": len(self.unresolved_gaps()),
            "weighted_score": round(self.weighted_score(), 2),
            "verdict": self.verdict.value if self.verdict else None,
        }

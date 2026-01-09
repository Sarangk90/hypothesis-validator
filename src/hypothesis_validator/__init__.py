"""Hypothesis Validator - Multi-agent hypothesis validation system."""

from hypothesis_validator.state import (
    Evidence,
    DimensionScore,
    Gap,
    Verdict,
    ValidationState,
)
from hypothesis_validator.orchestrator import HypothesisValidator

__version__ = "0.1.0"

__all__ = [
    "Evidence",
    "DimensionScore",
    "Gap",
    "Verdict",
    "ValidationState",
    "HypothesisValidator",
]

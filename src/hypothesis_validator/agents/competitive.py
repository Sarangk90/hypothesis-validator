"""Competitive intelligence validator agent."""

from hypothesis_validator.agents.base import BaseValidatorAgent
from hypothesis_validator.prompts.competitive import get_competitive_prompt


class CompetitiveValidator(BaseValidatorAgent):
    """Validator agent for competitive dimension.

    Investigates direct competitors, indirect competitors, big tech threats,
    recent startup activity, and defensibility analysis.
    """

    def get_dimension(self) -> str:
        """Return the dimension name."""
        return "competitive"

    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the competitive validation prompt."""
        return get_competitive_prompt(self.state.hypothesis, deep_dive_context)

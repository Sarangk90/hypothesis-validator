"""Technical validator agent."""

from hypothesis_validator.agents.base import BaseValidatorAgent
from hypothesis_validator.prompts.technical import get_technical_prompt


class TechnicalValidator(BaseValidatorAgent):
    """Validator agent for technical dimension.

    Investigates technical feasibility, architecture patterns,
    integration complexity, and build vs. buy analysis.
    """

    def get_dimension(self) -> str:
        """Return the dimension name."""
        return "technical"

    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the technical validation prompt."""
        return get_technical_prompt(self.state.hypothesis, deep_dive_context)

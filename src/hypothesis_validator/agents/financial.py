"""Financial validator agent."""

from hypothesis_validator.agents.base import BaseValidatorAgent
from hypothesis_validator.prompts.financial import get_financial_prompt


class FinancialValidator(BaseValidatorAgent):
    """Validator agent for financial dimension.

    Investigates pricing, unit economics, competitive pricing pressure,
    revenue model viability, and funding requirements.
    """

    def get_dimension(self) -> str:
        """Return the dimension name."""
        return "financial"

    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the financial validation prompt."""
        return get_financial_prompt(self.state.hypothesis, deep_dive_context)

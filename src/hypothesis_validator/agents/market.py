"""Market validator agent."""

from hypothesis_validator.agents.base import BaseValidatorAgent
from hypothesis_validator.prompts.market import get_market_prompt


class MarketValidator(BaseValidatorAgent):
    """Validator agent for market dimension.

    Investigates market size, pain points, buyer identification,
    timing analysis, and demand signals.
    """

    def get_dimension(self) -> str:
        """Return the dimension name."""
        return "market"

    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the market validation prompt."""
        return get_market_prompt(self.state.hypothesis, deep_dive_context)

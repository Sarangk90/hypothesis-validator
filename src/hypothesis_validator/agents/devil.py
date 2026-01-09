"""Devil's advocate validator agent."""

from hypothesis_validator.agents.base import BaseValidatorAgent
from hypothesis_validator.prompts.devil import get_devil_prompt


class DevilsAdvocate(BaseValidatorAgent):
    """Validator agent for devil's advocate dimension.

    Attacks the hypothesis and previous findings to identify failure modes,
    counter-evidence, and risks. Runs LAST after all other validators.

    NOTE: Scoring is INVERTED for this agent:
    - High score (8-10) = Many failure modes found = BAD for hypothesis
    - Low score (1-3) = Robust against attacks = GOOD for hypothesis
    """

    def get_dimension(self) -> str:
        """Return the dimension name."""
        return "devil_advocate"

    def get_prompt(self, deep_dive_context: str | None = None) -> str:
        """Generate the devil's advocate prompt.

        Includes previous findings for the agent to attack.
        """
        previous_findings = self.get_previous_findings_summary()
        return get_devil_prompt(
            self.state.hypothesis,
            previous_findings,
            deep_dive_context,
        )

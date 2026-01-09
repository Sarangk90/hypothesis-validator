"""Agent prompts for hypothesis validation."""

from hypothesis_validator.prompts.market import get_market_prompt
from hypothesis_validator.prompts.technical import get_technical_prompt
from hypothesis_validator.prompts.financial import get_financial_prompt
from hypothesis_validator.prompts.competitive import get_competitive_prompt
from hypothesis_validator.prompts.devil import get_devil_prompt
from hypothesis_validator.prompts.report import get_report_prompt

__all__ = [
    "get_market_prompt",
    "get_technical_prompt",
    "get_financial_prompt",
    "get_competitive_prompt",
    "get_devil_prompt",
    "get_report_prompt",
]

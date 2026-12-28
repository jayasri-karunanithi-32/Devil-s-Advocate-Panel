"""INSIGHT — Market Realist agent package."""

from .agent import run_insight, stream_insight
from .chains import execute_insight_analysis
from .prompt import INSIGHT_SYSTEM_PROMPT

__all__ = [
    "INSIGHT_SYSTEM_PROMPT",
    "execute_insight_analysis",
    "run_insight",
    "stream_insight",
]

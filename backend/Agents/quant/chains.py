"""Execution chain logic for the QUANT (Financial Analyst) agent."""

from typing import Optional

from .agent import run_quant


def execute_quant_analysis(prompt: str, context: Optional[str] = None) -> str:
    """Run QUANT financial analysis, optionally prepending structured context."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must be a non-empty string.")

    formatted_prompt = prompt.strip()
    if context and isinstance(context, str) and context.strip():
        formatted_prompt = f"Context:\n{context.strip()}\n\nStartup Pitch / Query:\n{formatted_prompt}"

    return run_quant(formatted_prompt)

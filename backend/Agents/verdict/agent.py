"""LLM execution for the VERDICT (Skeptical VC) agent."""

from typing import Optional

from llm.provider import DEFAULT_MAX_TOKENS, generate_response

from .prompt import VERDICT_SYSTEM_PROMPT


def run_verdict(
    prompt: str,
    *,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> str:
    """Execute the VERDICT (Skeptical VC) agent against a startup prompt."""
    return generate_response(
        prompt=prompt,
        system_prompt=VERDICT_SYSTEM_PROMPT,
        model=model,
        max_tokens=max_tokens,
    )

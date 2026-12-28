"""LLM execution for the QUANT (Financial Analyst) agent."""

from typing import Iterator, Optional

from llm.provider import DEFAULT_MAX_TOKENS, generate_response, generate_response_stream

from .prompt import QUANT_SYSTEM_PROMPT


def run_quant(
    prompt: str,
    *,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> str:
    """Execute the QUANT (Financial Analyst) agent against a startup prompt."""
    return generate_response(
        prompt=prompt,
        system_prompt=QUANT_SYSTEM_PROMPT,
        model=model,
        max_tokens=max_tokens,
    )


def stream_quant(
    prompt: str,
    *,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> Iterator[str]:
    """Stream the QUANT (Financial Analyst) agent response against a startup prompt."""
    return generate_response_stream(
        prompt=prompt,
        system_prompt=QUANT_SYSTEM_PROMPT,
        model=model,
        max_tokens=max_tokens,
    )

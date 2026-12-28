"""LLM execution for the INSIGHT (Market Realist) agent."""

from typing import Iterator, Optional

from llm.provider import DEFAULT_MAX_TOKENS, generate_response, generate_response_stream

from .prompt import INSIGHT_SYSTEM_PROMPT


def run_insight(
    prompt: str,
    *,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> str:
    """Execute the INSIGHT (Market Realist) agent against a startup prompt."""
    return generate_response(
        prompt=prompt,
        system_prompt=INSIGHT_SYSTEM_PROMPT,
        model=model,
        max_tokens=max_tokens,
    )


def stream_insight(
    prompt: str,
    *,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> Iterator[str]:
    """Stream the INSIGHT (Market Realist) agent response against a startup prompt."""
    return generate_response_stream(
        prompt=prompt,
        system_prompt=INSIGHT_SYSTEM_PROMPT,
        model=model,
        max_tokens=max_tokens,
    )

"""Shared LLM provider with Gemini primary and Groq automatic fallback."""

import os
from typing import Iterator, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_MAX_TOKENS = 1500
VALID_PROVIDERS = ("gemini", "groq")


def get_primary_provider(provider: Optional[str] = None) -> str:
    """Return the validated primary LLM provider ('gemini' or 'groq')."""
    selected = (provider or os.getenv("LLM_PRIMARY_PROVIDER", "gemini")).strip().lower()
    if selected not in VALID_PROVIDERS:
        raise ValueError(
            f"Unsupported LLM provider '{selected}'. Expected one of: {', '.join(VALID_PROVIDERS)}."
        )
    return selected


def get_gemini_model(model: Optional[str] = None) -> str:
    """Return the configured Gemini model name."""
    selected = (model or "").strip() or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    return selected or DEFAULT_GEMINI_MODEL


def get_groq_model(model: Optional[str] = None) -> str:
    """Return the configured Groq model name."""
    selected = (model or "").strip() or os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
    return selected or DEFAULT_GROQ_MODEL


def _call_gemini(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str],
    max_tokens: int,
) -> str:
    """Call Gemini via google-genai SDK."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set.")

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=get_gemini_model(model),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            max_output_tokens=max_tokens,
        ),
    )
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response.")
    return text


def _call_groq(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str],
    max_tokens: int,
) -> str:
    """Call Groq via groq SDK."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set.")

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=get_groq_model(model),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        max_tokens=max_tokens,
    )
    choices = getattr(response, "choices", None) or []
    if not choices:
        raise RuntimeError("Groq returned no choices.")
    message = getattr(choices[0], "message", None)
    text = (getattr(message, "content", None) or "").strip()
    if not text:
        raise RuntimeError("Groq returned an empty response.")
    return text


def _stream_gemini(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str],
    max_tokens: int,
) -> Iterator[str]:
    """Stream text chunks from Gemini via google-genai SDK."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set.")

    client = genai.Client(api_key=api_key)
    stream = client.models.generate_content_stream(
        model=get_gemini_model(model),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            max_output_tokens=max_tokens,
        ),
    )
    yielded = False
    for chunk in stream:
        text = getattr(chunk, "text", None) or ""
        if text:
            yielded = True
            yield text
    if not yielded:
        raise RuntimeError("Gemini returned an empty response.")


def _stream_groq(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str],
    max_tokens: int,
) -> Iterator[str]:
    """Stream text chunks from Groq via groq SDK."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set.")

    client = Groq(api_key=api_key)
    stream = client.chat.completions.create(
        model=get_groq_model(model),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        max_tokens=max_tokens,
        stream=True,
    )
    yielded = False
    for chunk in stream:
        choices = getattr(chunk, "choices", None) or []
        if not choices:
            continue
        delta = getattr(choices[0], "delta", None)
        content = getattr(delta, "content", None) or ""
        if content:
            yielded = True
            yield content
    if not yielded:
        raise RuntimeError("Groq returned an empty response.")


def _validate_generation_inputs(
    *,
    prompt: str,
    system_prompt: str,
    max_tokens: int,
    primary_provider: Optional[str],
) -> tuple[str, str]:
    """Validate common LLM inputs and return (primary, fallback) provider names."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must be a non-empty string.")
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError("System prompt must be a non-empty string.")
    if max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")

    primary = get_primary_provider(primary_provider)
    fallback = "groq" if primary == "gemini" else "gemini"

    has_gemini_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    has_groq_key = bool(os.getenv("GROQ_API_KEY", "").strip())
    if not has_gemini_key and not has_groq_key:
        raise ValueError(
            "Neither GEMINI_API_KEY nor GROQ_API_KEY is set. Configure at least one in .env."
        )
    return primary, fallback


def generate_response(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    primary_provider: Optional[str] = None,
) -> str:
    """Generate a response using the primary provider with automatic fallback."""
    primary, fallback = _validate_generation_inputs(
        prompt=prompt,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        primary_provider=primary_provider,
    )

    callers = {
        "gemini": _call_gemini,
        "groq": _call_groq,
    }

    errors: list[str] = []
    for index, provider_name in enumerate((primary, fallback)):
        # Only pass an explicit model override to the primary provider.
        provider_model = model if index == 0 else None
        try:
            return callers[provider_name](
                prompt=prompt.strip(),
                system_prompt=system_prompt.strip(),
                model=provider_model,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            errors.append(f"{provider_name}: {type(exc).__name__}: {exc}")

    raise RuntimeError(f"All LLM providers failed ({'; '.join(errors)}).")


def generate_response_stream(
    *,
    prompt: str,
    system_prompt: str,
    model: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    primary_provider: Optional[str] = None,
) -> Iterator[str]:
    """Stream a response using the primary provider with fallback before first chunk."""
    primary, fallback = _validate_generation_inputs(
        prompt=prompt,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        primary_provider=primary_provider,
    )

    streamers = {
        "gemini": _stream_gemini,
        "groq": _stream_groq,
    }

    errors: list[str] = []
    for index, provider_name in enumerate((primary, fallback)):
        provider_model = model if index == 0 else None
        yielded_any = False
        try:
            for chunk in streamers[provider_name](
                prompt=prompt.strip(),
                system_prompt=system_prompt.strip(),
                model=provider_model,
                max_tokens=max_tokens,
            ):
                yielded_any = True
                yield chunk
            return
        except Exception as exc:
            if yielded_any:
                raise RuntimeError(
                    f"{provider_name} stream interrupted after partial output: {type(exc).__name__}: {exc}"
                ) from exc
            errors.append(f"{provider_name}: {type(exc).__name__}: {exc}")

    raise RuntimeError(f"All LLM providers failed ({'; '.join(errors)}).")

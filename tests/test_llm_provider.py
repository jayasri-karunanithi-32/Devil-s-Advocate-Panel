"""Tests for LLM provider selection and automatic primary-to-fallback routing."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from llm.provider import generate_response


def test_generate_response_falls_back_to_groq_when_gemini_fails() -> None:
    """Positive: falls back to Groq automatically if primary Gemini call fails."""
    with (
        patch.dict(os.environ, {"GEMINI_API_KEY": "fake-g", "GROQ_API_KEY": "fake-q"}),
        patch("llm.provider._call_gemini", side_effect=RuntimeError("Gemini 503")),
        patch("llm.provider._call_groq", return_value="Groq fallback response") as mock_groq,
    ):
        output = generate_response(
            prompt="Evaluate this B2B pitch",
            system_prompt="You are a skeptical VC.",
            primary_provider="gemini",
        )

    assert output == "Groq fallback response"
    assert mock_groq.called


def test_generate_response_rejects_unsupported_provider() -> None:
    """Negative: raises ValueError when an unknown primary provider is specified."""
    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        generate_response(
            prompt="Evaluate this pitch",
            system_prompt="You are a skeptical VC.",
            primary_provider="unknown_llm",
        )

"""Tests for LLM provider selection and automatic primary-to-fallback routing."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from llm.provider import generate_response, generate_response_stream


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


def test_generate_response_stream_falls_back_to_groq_before_first_chunk() -> None:
    """Streaming falls back to Groq automatically if primary Gemini stream fails before yielding."""
    with (
        patch.dict(os.environ, {"GEMINI_API_KEY": "fake-g", "GROQ_API_KEY": "fake-q"}),
        patch("llm.provider._stream_gemini", side_effect=RuntimeError("Gemini 503")),
        patch("llm.provider._stream_groq", return_value=iter(["Groq ", "stream"])),
    ):
        chunks = list(
            generate_response_stream(
                prompt="Evaluate this B2B pitch",
                system_prompt="You are a skeptical VC.",
                primary_provider="gemini",
            )
        )

    assert chunks == ["Groq ", "stream"]


def test_generate_response_stream_raises_if_interrupted_after_partial_output() -> None:
    """Streaming does not silently mix fallback output if primary fails mid-stream."""
    def partial_gemini(**_kwargs):
        yield "Partial "
        raise RuntimeError("Connection reset")

    with (
        patch.dict(os.environ, {"GEMINI_API_KEY": "fake-g", "GROQ_API_KEY": "fake-q"}),
        patch("llm.provider._stream_gemini", side_effect=partial_gemini),
        patch("llm.provider._stream_groq", return_value=iter(["Should not run"])) as mock_groq,
    ):
        gen = generate_response_stream(
            prompt="Evaluate this B2B pitch",
            system_prompt="You are a skeptical VC.",
            primary_provider="gemini",
        )
        assert next(gen) == "Partial "
        with pytest.raises(RuntimeError, match="interrupted after partial output"):
            next(gen)

    assert not mock_groq.called

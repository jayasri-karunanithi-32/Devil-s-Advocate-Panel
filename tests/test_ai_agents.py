"""Tests for VERDICT, QUANT, and INSIGHT AI agent modules."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from Agents.insight import INSIGHT_SYSTEM_PROMPT, run_insight
from Agents.quant import QUANT_SYSTEM_PROMPT, run_quant
from Agents.verdict import VERDICT_SYSTEM_PROMPT, execute_verdict_analysis


def test_verdict_executes_with_context_and_prompt() -> None:
    """Positive: VERDICT formats context + pitch and returns LLM critique."""
    with patch("Agents.verdict.agent.generate_response", return_value="### Verdict: Conditional") as mock_gen:
        result = execute_verdict_analysis("AI logistics SaaS", context="Seed stage")

    assert result == "### Verdict: Conditional"
    call_kwargs = mock_gen.call_args.kwargs
    assert "Context:\nSeed stage" in call_kwargs["prompt"]
    assert "AI logistics SaaS" in call_kwargs["prompt"]
    assert call_kwargs["system_prompt"] == VERDICT_SYSTEM_PROMPT


def test_verdict_rejects_blank_prompt() -> None:
    """Negative: VERDICT rejects empty or whitespace-only prompts."""
    with pytest.raises(ValueError):
        execute_verdict_analysis("   ")


def test_quant_uses_quant_system_prompt() -> None:
    """Positive: QUANT passes QUANT_SYSTEM_PROMPT to generate_response."""
    with patch("Agents.quant.agent.generate_response", return_value="### Financial Viability: Fragile") as mock_gen:
        result = run_quant("Monthly burn is ₹5,00,000")

    assert result == "### Financial Viability: Fragile"
    assert mock_gen.call_args.kwargs["system_prompt"] == QUANT_SYSTEM_PROMPT


def test_quant_rejects_empty_prompt() -> None:
    """Negative: QUANT raises ValueError when given an empty prompt."""
    with pytest.raises(ValueError):
        run_quant("")


def test_insight_returns_market_analysis() -> None:
    """Positive: INSIGHT passes INSIGHT_SYSTEM_PROMPT and returns market critique."""
    with patch("Agents.insight.agent.generate_response", return_value="### Market Reality: Unvalidated") as mock_gen:
        result = run_insight("Targeting mid-market warehouses")

    assert result == "### Market Reality: Unvalidated"
    assert mock_gen.call_args.kwargs["system_prompt"] == INSIGHT_SYSTEM_PROMPT


def test_insight_raises_when_providers_fail() -> None:
    """Negative: INSIGHT propagates RuntimeError when all LLM providers fail."""
    with patch("Agents.insight.agent.generate_response", side_effect=RuntimeError("All LLM providers failed")):
        with pytest.raises(RuntimeError):
            run_insight("Targeting mid-market warehouses")

"""Tests for Supervisor consolidation and direct 1-on-1 agent orchestration."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from supervisor import SessionAccessError, consolidate_assessments, orchestrate_agent_chat


def test_consolidate_and_orchestrate_agent_chat_succeeds() -> None:
    """Positive: consolidates panel responses and runs single-agent chat with session context."""
    sample_session = {
        "id": "pitch_001",
        "pitch": {"startupName": "GridPulse", "industry": "Energy"},
        "messages": [],
    }
    responses = [
        {"agent_id": "vc_agent", "agent_name": "Skeptical VC", "answer": "Needs stronger moat."},
        {"agent_id": "finance_agent", "agent_name": "Financial Analyst", "answer": "Watch CAC payback."},
        {"agent_id": "market_agent", "agent_name": "Market Realist", "answer": "Long enterprise sales cycle."},
    ]

    with patch("supervisor.supervisor.generate_response", return_value="- Prove moat and CAC payback."):
        summary = consolidate_assessments(responses, sample_session["pitch"])

    assert summary == "- Prove moat and CAC payback."

    mock_invoke = AsyncMock(
        return_value={"agent_id": "finance_agent", "agent_name": "Financial Analyst", "answer": "Target < 12m payback."}
    )
    with patch("supervisor.supervisor.get_user_session", return_value=sample_session):
        chat_result = asyncio.run(
            orchestrate_agent_chat(
                agent_id="finance_agent",
                prompt="How should we lower CAC?",
                user_id="user-1",
                session_id="pitch_001",
                invoke_fn=mock_invoke,
            )
        )

    assert chat_result["agent_id"] == "finance_agent"
    assert chat_result["answer"] == "Target < 12m payback."


def test_orchestrate_agent_chat_raises_for_unowned_session() -> None:
    """Negative: raises SessionAccessError when session is missing or belongs to another user."""
    with patch("supervisor.supervisor.get_user_session", return_value=None):
        with pytest.raises(SessionAccessError):
            asyncio.run(
                orchestrate_agent_chat(
                    agent_id="vc_agent",
                    prompt="Follow-up question",
                    user_id="user-other",
                    session_id="pitch_secret",
                )
            )

"""Tests for Supervisor consolidation and direct 1-on-1 agent orchestration."""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest

from supervisor import (
    SessionAccessError,
    consolidate_assessments,
    orchestrate_agent_chat,
    orchestrate_panel_stream,
)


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


def test_orchestrate_panel_stream_independent_parallel_and_supervisor_after_all_complete() -> None:
    """All three personas stream independently and supervisor runs only after all three finish."""
    events: list[dict] = []
    supervisor_saw_all_done = False

    def fake_stream(agent_id: str, _prompt: str):
        if agent_id == "vc_agent":
            yield "VC-1 "
            time.sleep(0.01)
            yield "VC-2"
        elif agent_id == "market_agent":
            time.sleep(0.02)
            yield "MKT-1 "
            time.sleep(0.02)
            yield "MKT-2"
        else:
            time.sleep(0.04)
            yield "FIN-1 "
            time.sleep(0.04)
            yield "FIN-2"

    def fake_consolidate(responses, _pitch=None):
        nonlocal supervisor_saw_all_done
        done_ids = {e["agent_id"] for e in events if e["type"] == "agent_done"}
        supervisor_saw_all_done = done_ids == {"vc_agent", "finance_agent", "market_agent"}
        return f"Summary of {len(responses)} agents"

    async def collect():
        async for ev in orchestrate_panel_stream(
            prompt="Evaluate GridPulse",
            user_id="user-1",
            stream_fn=fake_stream,
        ):
            events.append(ev)

    with patch("supervisor.supervisor.consolidate_assessments", side_effect=fake_consolidate):
        asyncio.run(collect())

    done_order = [e["agent_id"] for e in events if e["type"] == "agent_done"]
    assert set(done_order) == {"vc_agent", "finance_agent", "market_agent"}
    assert done_order[0] == "vc_agent"
    assert done_order[-1] == "finance_agent"

    vc_done_idx = next(
        i for i, e in enumerate(events) if e["type"] == "agent_done" and e["agent_id"] == "vc_agent"
    )
    fin_last_chunk_idx = max(
        i for i, e in enumerate(events) if e["type"] == "chunk" and e["agent_id"] == "finance_agent"
    )
    assert vc_done_idx < fin_last_chunk_idx
    assert supervisor_saw_all_done is True
    assert events[-1]["type"] == "done"
    assert events[-1]["consolidated_summary"] == "Summary of 3 agents"

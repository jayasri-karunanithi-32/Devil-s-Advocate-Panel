"""Tests for FastAPI /analyze and /chat/{agent_id} integration and validation."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from main import app
from tests.conftest import TEST_JWT_SECRET, TEST_SUPABASE_URL, make_hs256_token

client = TestClient(app)


def test_analyze_and_chat_endpoints_return_expected_json() -> None:
    """Positive: /analyze and /chat/{agent_id} return structured panel and agent JSON."""
    token = make_hs256_token()
    mock_panel = {
        "responses": [
            {"agent_id": "vc_agent", "agent_name": "Skeptical VC", "answer": "VC view"},
            {"agent_id": "finance_agent", "agent_name": "Financial Analyst", "answer": "Quant view"},
            {"agent_id": "market_agent", "agent_name": "Market Realist", "answer": "Market view"},
        ],
        "consolidated_summary": "- Top risk: prove retention.",
    }
    mock_chat = {
        "agent_id": "quant" if False else "finance_agent",
        "agent_name": "Financial Analyst",
        "answer": "Unit economics check.",
    }

    with (
        patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}),
        patch("main.orchestrate_panel", AsyncMock(return_value=mock_panel)),
        patch("main.orchestrate_agent_chat", AsyncMock(return_value=mock_chat)),
    ):
        analyze_res = client.post(
            "/analyze",
            json={"prompt": "B2B supply chain SaaS"},
            headers={"Authorization": f"Bearer {token}"},
        )
        chat_res = client.post(
            "/chat/finance_agent",
            json={"prompt": "Check burn rate"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert analyze_res.status_code == 200
    assert len(analyze_res.json()["responses"]) == 3
    assert analyze_res.json()["consolidated_summary"] == "- Top risk: prove retention."
    assert chat_res.status_code == 200
    assert chat_res.json()["answer"] == "Unit economics check."


def test_analyze_blank_prompt_returns_400_and_invalid_agent_returns_404() -> None:
    """Negative: blank /analyze prompt returns 400 and unknown /chat agent returns 404."""
    token = make_hs256_token()
    with patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}):
        analyze_res = client.post(
            "/analyze",
            json={"prompt": "   "},
            headers={"Authorization": f"Bearer {token}"},
        )
        chat_res = client.post(
            "/chat/nonexistent_agent",
            json={"prompt": "Hello"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert analyze_res.status_code == 400
    assert chat_res.status_code == 404


def test_analyze_stream_endpoint_emits_sse_events_and_validates_blank_prompt() -> None:
    """POST /analyze/stream emits SSE data frames and rejects blank prompts with 400."""
    token = make_hs256_token()

    async def fake_stream(**_kwargs):
        yield {"type": "chunk", "agent_id": "vc_agent", "agent_name": "Skeptical VC", "delta": "Hello "}
        yield {"type": "agent_done", "agent_id": "vc_agent", "agent_name": "Skeptical VC", "answer": "Hello"}
        yield {
            "type": "done",
            "responses": [{"agent_id": "vc_agent", "agent_name": "Skeptical VC", "answer": "Hello"}],
            "consolidated_summary": "Summary",
        }

    with (
        patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}),
        patch("main.orchestrate_panel_stream", side_effect=fake_stream),
    ):
        stream_res = client.post(
            "/analyze/stream",
            json={"prompt": "B2B supply chain SaaS"},
            headers={"Authorization": f"Bearer {token}"},
        )
        blank_res = client.post(
            "/analyze/stream",
            json={"prompt": "   "},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert stream_res.status_code == 200
    assert stream_res.headers["content-type"].startswith("text/event-stream")
    frames = [
        json.loads(line.removeprefix("data: "))
        for line in stream_res.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [f["type"] for f in frames] == ["chunk", "agent_done", "done"]
    assert blank_res.status_code == 400

"""Unit and API tests for Supervisor orchestration and persistent memory."""

from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import jwt
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402
from supervisor import (  # noqa: E402
    SessionAccessError,
    build_agent_prompt,
    orchestrate_panel,
    summarize_older_messages,
)

TEST_SUPABASE_URL = "https://example.supabase.co"
TEST_JWT_SECRET = "test-super-secret-jwt-key-at-least-32-bytes"


def _make_token(sub: str = "user-a") -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": sub,
            "email": f"{sub}@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": f"{TEST_SUPABASE_URL}/auth/v1",
            "iat": now,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _sample_session(msg_count: int = 4) -> dict:
    messages = []
    for idx in range(msg_count):
        if idx % 2 == 0:
            messages.append(
                {
                    "id": f"m_{idx}",
                    "round": idx // 2 + 1,
                    "authorType": "agent",
                    "agentId": "vc_agent",
                    "agentName": "Skeptical VC",
                    "content": f"VC challenge {idx}",
                }
            )
        else:
            messages.append(
                {
                    "id": f"m_{idx}",
                    "round": idx // 2 + 1,
                    "authorType": "founder",
                    "content": f"Founder defense {idx}",
                }
            )
    return {
        "id": "pitch_123",
        "pitch": {"startupName": "TestCo", "industry": "SaaS"},
        "status": "active",
        "currentRound": 2,
        "maxRounds": 4,
        "messages": messages,
    }


class TestSupervisorMemory(unittest.TestCase):
    """Verify supervisor history summarization, context injection, and isolation."""

    def test_summarize_older_messages_triggers_above_limit(self) -> None:
        session = _sample_session(msg_count=10)
        with patch("supervisor.supervisor.generate_response", return_value="Summary bullet"):
            summary, recent = summarize_older_messages(session["messages"], recent_limit=6)
        self.assertEqual(summary, "Summary bullet")
        self.assertEqual(len(recent), 6)

    def test_summarize_older_messages_fallback_on_llm_error(self) -> None:
        session = _sample_session(msg_count=8)
        with patch("supervisor.supervisor.generate_response", side_effect=RuntimeError("offline")):
            summary, recent = summarize_older_messages(session["messages"], recent_limit=4)
        self.assertIn("Earlier rounds (condensed):", summary)
        self.assertEqual(len(recent), 4)

    def test_build_agent_prompt_includes_agent_prior_stance(self) -> None:
        session = _sample_session(msg_count=4)
        prompt = build_agent_prompt("New founder answer", session, "vc_agent")
        self.assertIn("YOUR ORIGINAL & PRIOR ANALYSIS IN THIS SESSION", prompt)
        self.assertIn("VC challenge 0", prompt)
        self.assertIn("New founder answer", prompt)

    def test_direct_chat_history_isolated_per_agent(self) -> None:
        session = _sample_session(msg_count=2)
        session["messages"].extend(
            [
                {
                    "id": "d_1",
                    "round": 1,
                    "authorType": "founder",
                    "targetAgentId": "finance_agent",
                    "channel": "direct",
                    "content": "Secret finance burn question",
                },
                {
                    "id": "d_2",
                    "round": 1,
                    "authorType": "agent",
                    "agentId": "finance_agent",
                    "targetAgentId": "finance_agent",
                    "channel": "direct",
                    "content": "Quant burn reply",
                },
            ]
        )
        vc_prompt = build_agent_prompt("VC follow-up", session, "vc_agent")
        fin_prompt = build_agent_prompt("Quant follow-up", session, "finance_agent")
        self.assertNotIn("Secret finance burn question", vc_prompt)
        self.assertIn("Secret finance burn question", fin_prompt)

    def test_orchestrate_panel_consolidates_all_agents(self) -> None:
        import asyncio

        session = _sample_session(msg_count=2)
        seen_prompts: dict[str, str] = {}

        async def fake_invoke(agent_id: str, prompt: str) -> dict[str, str]:
            seen_prompts[agent_id] = prompt
            return {"agent_id": agent_id, "agent_name": agent_id, "answer": f"ans_{agent_id}"}

        with (
            patch("supervisor.supervisor.get_user_session", return_value=session),
            patch("supervisor.supervisor.generate_response", return_value="Consolidated takeaway"),
        ):
            result = asyncio.run(
                orchestrate_panel(
                    prompt="Follow-up",
                    user_id="user-a",
                    session_id="pitch_123",
                    invoke_fn=fake_invoke,
                )
            )

        self.assertEqual(len(result["responses"]), 3)
        self.assertEqual(result["consolidated_summary"], "Consolidated takeaway")
        self.assertIn("TestCo", seen_prompts["vc_agent"])

    def test_session_isolation_rejects_foreign_session(self) -> None:
        token = _make_token(sub="user-b")
        client = TestClient(app)
        with (
            patch.dict(
                os.environ,
                {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET},
            ),
            patch("supervisor.supervisor.get_user_session", return_value=None) as mock_get,
        ):
            res = client.post(
                "/analyze",
                json={"prompt": "Follow-up", "session_id": "pitch_other_user"},
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 404)
        mock_get.assert_called_once_with("user-b", "pitch_other_user")

    def test_delete_agent_chat_endpoint(self) -> None:
        token = _make_token(sub="user-a")
        client = TestClient(app)
        updated_session = _sample_session(msg_count=2)
        with (
            patch.dict(
                os.environ,
                {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET},
            ),
            patch("main.delete_agent_chat_messages", return_value=updated_session) as mock_del,
        ):
            res = client.delete(
                "/sessions/pitch_123/chat/vc_agent",
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["session"]["id"], "pitch_123")
        mock_del.assert_called_once_with(
            user_id="user-a",
            session_id="pitch_123",
            agent_id="vc_agent",
        )

    def test_currency_rate_endpoint_returns_null_when_unavailable(self) -> None:
        client = TestClient(app)
        with patch("main.get_usd_to_inr_rate", return_value=None):
            res = client.get("/currency/rate")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"base": "USD", "target": "INR", "rate": None})


if __name__ == "__main__":
    unittest.main()

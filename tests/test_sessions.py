"""Tests for user-scoped pitch session CRUD and direct-chat deletion endpoints."""

from __future__ import annotations

import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from tests.conftest import TEST_JWT_SECRET, TEST_SUPABASE_URL, make_hs256_token

client = TestClient(app)


def _auth_headers(sub: str = "user-123") -> dict[str, str]:
    return {"Authorization": f"Bearer {make_hs256_token(sub=sub)}"}


def test_session_lifecycle_create_list_patch_and_delete_direct_chat() -> None:
    """Positive: authenticated user can create, list, update, and clear direct chat on sessions."""
    sample_session = {
        "id": "pitch_abc123",
        "pitch": {"startupName": "NovaPay", "industry": "Fintech"},
        "status": "active",
        "currentRound": 1,
        "maxRounds": 4,
        "messages": [
            {"id": "m1", "round": 1, "authorType": "agent", "agentId": "vc_agent", "content": "Panel critique"},
            {"id": "d1", "round": 1, "authorType": "founder", "targetAgentId": "vc_agent", "channel": "direct", "content": "Direct Q"},
        ],
        "createdAt": "2026-12-21T00:00:00+00:00",
        "updatedAt": "2026-12-21T00:00:00+00:00",
        "isDemo": False,
    }
    cleared_session = {**sample_session, "messages": [sample_session["messages"][0]]}

    with (
        patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}),
        patch("main.create_user_session", return_value=sample_session),
        patch("main.list_user_sessions", return_value=[sample_session]),
        patch("main.update_user_session", return_value={**sample_session, "currentRound": 2}),
        patch("main.delete_agent_chat_messages", return_value=cleared_session),
    ):
        create_res = client.post(
            "/sessions",
            json={"pitch": {"startupName": "NovaPay"}, "messages": [], "maxRounds": 4},
            headers=_auth_headers(),
        )
        list_res = client.get("/sessions", headers=_auth_headers())
        patch_res = client.patch("/sessions/pitch_abc123", json={"currentRound": 2}, headers=_auth_headers())
        del_res = client.delete("/sessions/pitch_abc123/chat/vc_agent", headers=_auth_headers())

    assert create_res.status_code == 200
    assert create_res.json()["session"]["id"] == "pitch_abc123"
    assert list_res.status_code == 200
    assert len(list_res.json()["sessions"]) == 1
    assert patch_res.status_code == 200
    assert patch_res.json()["session"]["currentRound"] == 2
    assert del_res.status_code == 200
    assert len(del_res.json()["session"]["messages"]) == 1


def test_session_endpoints_return_404_when_not_found_or_invalid_agent() -> None:
    """Negative: missing/unowned sessions and invalid agent IDs return HTTP 404."""
    with (
        patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}),
        patch("main.get_user_session", return_value=None),
        patch("main.update_user_session", return_value=None),
    ):
        get_res = client.get("/sessions/missing_id", headers=_auth_headers())
        patch_res = client.patch("/sessions/missing_id", json={"status": "completed"}, headers=_auth_headers())
        del_res = client.delete("/sessions/pitch_abc123/chat/invalid_agent", headers=_auth_headers())

    assert get_res.status_code == 404
    assert patch_res.status_code == 404
    assert del_res.status_code == 404

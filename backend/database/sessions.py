"""Supabase repository helpers for user-scoped pitch sessions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from database.supabase import format_supabase_error, get_supabase_client

SESSIONS_TABLE = "pitch_sessions"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_camel_session(row: dict[str, Any]) -> dict[str, Any]:
    """Map a database row to the frontend PitchSession shape."""
    return {
        "id": row["id"],
        "pitch": row["pitch"],
        "status": row["status"],
        "currentRound": row["current_round"],
        "maxRounds": row["max_rounds"],
        "messages": row.get("messages") or [],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "isDemo": False,
    }


def list_user_sessions(user_id: str) -> list[dict[str, Any]]:
    """Return all pitch sessions belonging to the authenticated user."""
    client = get_supabase_client()
    try:
        response = (
            client.table(SESSIONS_TABLE)
            .select("*")
            .eq("user_id", user_id)
            .order("updated_at", desc=True)
            .execute()
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to list sessions: {format_supabase_error(exc)}") from exc

    rows = response.data or []
    return [_to_camel_session(row) for row in rows]


def get_user_session(user_id: str, session_id: str) -> Optional[dict[str, Any]]:
    """Return a single pitch session if owned by the authenticated user."""
    client = get_supabase_client()
    try:
        response = (
            client.table(SESSIONS_TABLE)
            .select("*")
            .eq("id", session_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to load session: {format_supabase_error(exc)}") from exc

    rows = response.data or []
    return _to_camel_session(rows[0]) if rows else None


def create_user_session(
    user_id: str,
    pitch: dict[str, Any],
    messages: list[dict[str, Any]],
    max_rounds: int = 4,
) -> dict[str, Any]:
    """Persist a new pitch session for the authenticated user."""
    client = get_supabase_client()
    now = _utc_now_iso()
    record = {
        "id": f"pitch_{uuid4().hex[:12]}",
        "user_id": user_id,
        "status": "active",
        "current_round": 1,
        "max_rounds": max_rounds,
        "pitch": pitch,
        "messages": messages,
        "created_at": now,
        "updated_at": now,
    }
    try:
        response = client.table(SESSIONS_TABLE).insert(record).execute()
    except Exception as exc:
        raise RuntimeError(f"Failed to create session: {format_supabase_error(exc)}") from exc

    rows = response.data or [record]
    return _to_camel_session(rows[0])


def update_user_session(
    user_id: str,
    session_id: str,
    updates: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """Update an existing pitch session owned by the authenticated user."""
    existing = get_user_session(user_id, session_id)
    if not existing:
        return None

    payload: dict[str, Any] = {"updated_at": _utc_now_iso()}
    if "messages" in updates and updates["messages"] is not None:
        payload["messages"] = updates["messages"]
    if "currentRound" in updates and updates["currentRound"] is not None:
        payload["current_round"] = updates["currentRound"]
    if "status" in updates and updates["status"] is not None:
        payload["status"] = updates["status"]

    client = get_supabase_client()
    try:
        response = (
            client.table(SESSIONS_TABLE)
            .update(payload)
            .eq("id", session_id)
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to update session: {format_supabase_error(exc)}") from exc

    rows = response.data or []
    return _to_camel_session(rows[0]) if rows else None


def delete_agent_chat_messages(
    user_id: str,
    session_id: str,
    agent_id: str,
) -> Optional[dict[str, Any]]:
    """Delete independent direct-chat messages for a single persona and persist."""
    existing = get_user_session(user_id, session_id)
    if not existing:
        return None

    messages = existing.get("messages") or []
    remaining = [
        msg
        for msg in messages
        if not (
            msg.get("channel") == "direct"
            and (msg.get("targetAgentId") == agent_id or msg.get("agentId") == agent_id)
        )
    ]
    return update_user_session(user_id, session_id, {"messages": remaining})

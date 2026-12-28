"""Supervisor orchestration package for Devil's Advocate Panel."""

from .supervisor import (
    AGENT_SPECS,
    SessionAccessError,
    build_agent_prompt,
    consolidate_assessments,
    load_session_context,
    orchestrate_agent_chat,
    orchestrate_panel,
    orchestrate_panel_stream,
    summarize_older_messages,
)

__all__ = [
    "AGENT_SPECS",
    "SessionAccessError",
    "build_agent_prompt",
    "consolidate_assessments",
    "load_session_context",
    "orchestrate_agent_chat",
    "orchestrate_panel",
    "orchestrate_panel_stream",
    "summarize_older_messages",
]

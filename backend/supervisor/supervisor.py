"""Supervisor orchestration and persistent conversational memory for DEVIL."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Optional

from Agents.insight import run_insight
from Agents.quant import run_quant
from Agents.verdict import run_verdict
from database.sessions import get_user_session
from llm.provider import generate_response
from services.currency import get_currency_instruction

from .prompt import (
    SUPERVISOR_CONSOLIDATION_PROMPT,
    SUPERVISOR_SUMMARY_PROMPT,
)

logger = logging.getLogger(__name__)

RECENT_MESSAGE_LIMIT = 6
SUMMARY_MAX_TOKENS = 450
CONSOLIDATION_MAX_TOKENS = 450

AGENT_SPECS: dict[str, tuple[str, Callable[[str], str]]] = {
    "vc_agent": ("Skeptical VC", run_verdict),
    "finance_agent": ("Financial Analyst", run_quant),
    "market_agent": ("Market Realist", run_insight),
}

InvokeAgentFn = Callable[[str, str], Awaitable[dict[str, str]]]


class SessionAccessError(LookupError):
    """Raised when a session does not exist or is not owned by the user."""


def _format_message_line(msg: dict[str, Any]) -> str:
    """Format a single stored message into a readable transcript line."""
    round_num = msg.get("round", "?")
    author_type = msg.get("authorType", "unknown")
    if author_type == "founder":
        speaker = "FOUNDER"
    else:
        speaker = str(msg.get("agentName") or msg.get("agentId") or "AGENT")
    content = str(msg.get("content", "")).strip()
    return f"[Round {round_num} - {speaker}]: {content}"


def _build_extractive_fallback(messages: list[dict[str, Any]]) -> str:
    """Build a compact deterministic summary if LLM summarization is unavailable."""
    lines = [_format_message_line(m)[:220] for m in messages[-6:]]
    return "Earlier rounds (condensed):\n" + "\n".join(lines)


def summarize_older_messages(
    messages: list[dict[str, Any]],
    recent_limit: int = RECENT_MESSAGE_LIMIT,
) -> tuple[str, list[dict[str, Any]]]:
    """Summarize older messages when history exceeds recent_limit."""
    if len(messages) <= recent_limit:
        return "", messages

    older = messages[:-recent_limit]
    recent = messages[-recent_limit:]
    transcript = "\n\n".join(_format_message_line(m) for m in older)
    try:
        summary = generate_response(
            prompt=f"Summarize these earlier panel rounds:\n\n{transcript}",
            system_prompt=SUPERVISOR_SUMMARY_PROMPT,
            max_tokens=SUMMARY_MAX_TOKENS,
        )
        return summary.strip(), recent
    except Exception as exc:
        logger.warning("Supervisor summary fallback used: %s", exc)
        return _build_extractive_fallback(older), recent


def _format_pitch_brief(pitch: dict[str, Any]) -> str:
    """Format stored pitch metadata into a concise context block."""
    if not pitch:
        return ""
    fields = [
        ("Startup", pitch.get("startupName")),
        ("Industry", pitch.get("industry")),
        ("Problem", pitch.get("problemStatement")),
        ("Solution", pitch.get("proposedSolution")),
        ("Target ICP", pitch.get("targetAudience")),
        ("Business Model", pitch.get("businessModel")),
        ("Revenue Model", pitch.get("revenueModel")),
        ("Funding", pitch.get("fundingRequirement")),
    ]
    lines = [f"{label}: {val}" for label, val in fields if val]
    return "\n".join(lines)


def _filter_agent_messages(
    messages: list[dict[str, Any]],
    agent_id: str,
) -> list[dict[str, Any]]:
    """Keep shared panel messages and direct-chat messages belonging to agent_id."""
    filtered: list[dict[str, Any]] = []
    for msg in messages:
        if msg.get("channel") == "direct":
            if msg.get("targetAgentId") == agent_id or msg.get("agentId") == agent_id:
                filtered.append(msg)
        else:
            filtered.append(msg)
    return filtered


def build_agent_prompt(
    base_prompt: str,
    session: Optional[dict[str, Any]],
    agent_id: str,
) -> str:
    """Build an agent-specific prompt enriched with persistent session memory."""
    currency_note = get_currency_instruction()
    if not session:
        return f"{currency_note}\n\n{base_prompt}"

    all_messages: list[dict[str, Any]] = list(session.get("messages") or [])
    messages = _filter_agent_messages(all_messages, agent_id)
    summary, recent = summarize_older_messages(messages)
    own_msgs = [
        _format_message_line(m)
        for m in messages
        if m.get("authorType") == "agent" and m.get("agentId") == agent_id
    ]
    own_prior = own_msgs[:1] + own_msgs[-1:] if len(own_msgs) > 1 else own_msgs

    sections: list[str] = [currency_note]
    pitch_brief = _format_pitch_brief(session.get("pitch") or {})
    if pitch_brief:
        sections.append(f"--- PITCH CONTEXT ---\n{pitch_brief}")
    if summary:
        sections.append(f"--- EARLIER ROUNDS SUMMARY ---\n{summary}")
    if own_prior:
        sections.append("--- YOUR ORIGINAL & PRIOR ANALYSIS IN THIS SESSION ---\n" + "\n\n".join(own_prior))
    if recent:
        recent_block = "\n\n".join(_format_message_line(m) for m in recent)
        sections.append(f"--- RECENT SESSION HISTORY ---\n{recent_block}")

    sections.append(f"--- CURRENT INPUT ---\n{base_prompt.strip()}")
    return "\n\n".join(sections)


def load_session_context(user_id: str, session_id: str) -> dict[str, Any]:
    """Load a user-owned session from Supabase or raise SessionAccessError."""
    session = get_user_session(user_id, session_id)
    if not session:
        raise SessionAccessError("Session not found or access denied.")
    return session


async def _default_invoke(agent_id: str, prompt: str) -> dict[str, str]:
    """Default agent runner executing synchronously in a worker thread."""
    agent_name, agent_fn = AGENT_SPECS[agent_id]
    answer = await asyncio.to_thread(agent_fn, prompt)
    return {"agent_id": agent_id, "agent_name": agent_name, "answer": answer}


def consolidate_assessments(
    responses: list[dict[str, str]],
    pitch: Optional[dict[str, Any]] = None,
) -> str:
    """Consolidate VERDICT, QUANT, and INSIGHT responses into one synthesis."""
    if not responses:
        return ""
    startup = (pitch or {}).get("startupName", "Startup")
    panel_block = "\n\n".join(
        f"[{r.get('agent_name', r.get('agent_id'))}]: {r.get('answer', '')}"
        for r in responses
    )
    try:
        return generate_response(
            prompt=f"Startup: {startup}\n\nPanel Assessments:\n{panel_block}",
            system_prompt=SUPERVISOR_CONSOLIDATION_PROMPT,
            max_tokens=CONSOLIDATION_MAX_TOKENS,
        ).strip()
    except Exception as exc:
        logger.warning("Supervisor consolidation fallback used: %s", exc)
        return " | ".join(
            f"{r.get('agent_name', r.get('agent_id'))}: {str(r.get('answer', ''))[:140]}"
            for r in responses
        )


async def orchestrate_panel(
    prompt: str,
    user_id: str,
    session_id: Optional[str] = None,
    invoke_fn: Optional[InvokeAgentFn] = None,
) -> dict[str, Any]:
    """Coordinate all three agents with persistent session memory."""
    session = load_session_context(user_id, session_id) if session_id else None
    runner = invoke_fn or _default_invoke
    tasks = [
        runner(agent_id, build_agent_prompt(prompt, session, agent_id))
        for agent_id in AGENT_SPECS
    ]
    responses = list(await asyncio.gather(*tasks))
    pitch = (session or {}).get("pitch")
    consolidated_summary = await asyncio.to_thread(
        consolidate_assessments, responses, pitch
    )
    return {
        "responses": responses,
        "consolidated_summary": consolidated_summary,
    }


async def orchestrate_agent_chat(
    agent_id: str,
    prompt: str,
    user_id: str,
    session_id: Optional[str] = None,
    invoke_fn: Optional[InvokeAgentFn] = None,
) -> dict[str, str]:
    """Run a single agent with persistent session memory."""
    session = load_session_context(user_id, session_id) if session_id else None
    runner = invoke_fn or _default_invoke
    enriched_prompt = build_agent_prompt(prompt, session, agent_id)
    return await runner(agent_id, enriched_prompt)

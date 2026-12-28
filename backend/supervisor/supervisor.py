"""Supervisor orchestration and persistent conversational memory for DEVIL."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any, AsyncIterator, Awaitable, Callable, Iterator, Optional

from Agents.insight import run_insight, stream_insight
from Agents.quant import run_quant, stream_quant
from Agents.verdict import run_verdict, stream_verdict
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

AGENT_STREAM_SPECS: dict[str, tuple[str, Callable[[str], Iterator[str]]]] = {
    "vc_agent": ("Skeptical VC", stream_verdict),
    "finance_agent": ("Financial Analyst", stream_quant),
    "market_agent": ("Market Realist", stream_insight),
}

InvokeAgentFn = Callable[[str, str], Awaitable[dict[str, str]]]
StreamAgentFn = Callable[[str, str], Iterator[str]]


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


def _default_stream(agent_id: str, prompt: str) -> Iterator[str]:
    """Default synchronous stream runner for a persona agent."""
    _, stream_fn = AGENT_STREAM_SPECS[agent_id]
    return stream_fn(prompt)


async def orchestrate_panel_stream(
    prompt: str,
    user_id: str,
    session_id: Optional[str] = None,
    session: Optional[dict[str, Any]] = None,
    stream_fn: Optional[StreamAgentFn] = None,
    stop_event: Optional[threading.Event] = None,
) -> AsyncIterator[dict[str, Any]]:
    """Stream all three personas in parallel, then run supervisor consolidation."""
    active_session = (
        session
        if session is not None
        else (load_session_context(user_id, session_id) if session_id else None)
    )
    streamer = stream_fn or _default_stream
    cancel_event = stop_event or threading.Event()
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _consume_sync_stream(agent_id: str, agent_name: str, enriched_prompt: str) -> None:
        chunks: list[str] = []
        try:
            for delta in streamer(agent_id, enriched_prompt):
                if cancel_event.is_set():
                    return
                if delta:
                    chunks.append(delta)
                    loop.call_soon_threadsafe(
                        queue.put_nowait,
                        {
                            "type": "chunk",
                            "agent_id": agent_id,
                            "agent_name": agent_name,
                            "delta": delta,
                        },
                    )
            full_answer = "".join(chunks).strip()
            if not full_answer:
                raise RuntimeError(f"{agent_name} returned an empty response.")
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {
                    "type": "agent_done",
                    "agent_id": agent_id,
                    "agent_name": agent_name,
                    "answer": full_answer,
                },
            )
        except Exception as exc:
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {
                    "type": "agent_error",
                    "agent_id": agent_id,
                    "agent_name": agent_name,
                    "error": str(exc),
                    "partial": "".join(chunks),
                },
            )

    async def _run_one_agent(agent_id: str) -> None:
        agent_name, _ = AGENT_STREAM_SPECS[agent_id]
        try:
            enriched_prompt = await asyncio.to_thread(
                build_agent_prompt, prompt, active_session, agent_id
            )
            if cancel_event.is_set():
                return
            await asyncio.to_thread(_consume_sync_stream, agent_id, agent_name, enriched_prompt)
        except Exception as exc:
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {
                    "type": "agent_error",
                    "agent_id": agent_id,
                    "agent_name": agent_name,
                    "error": str(exc),
                    "partial": "",
                },
            )

    tasks = [asyncio.create_task(_run_one_agent(agent_id)) for agent_id in AGENT_STREAM_SPECS]
    completed_responses: dict[str, dict[str, str]] = {}
    finished_count = 0
    total_agents = len(AGENT_STREAM_SPECS)

    try:
        while finished_count < total_agents:
            if cancel_event.is_set():
                return
            event = await queue.get()
            event_type = event.get("type")
            if event_type == "agent_done":
                completed_responses[event["agent_id"]] = {
                    "agent_id": event["agent_id"],
                    "agent_name": event["agent_name"],
                    "answer": event["answer"],
                }
                finished_count += 1
            elif event_type == "agent_error":
                finished_count += 1
            yield event

        await asyncio.gather(*tasks, return_exceptions=True)
        if cancel_event.is_set():
            return

        ordered_responses = [
            completed_responses[agent_id]
            for agent_id in AGENT_STREAM_SPECS
            if agent_id in completed_responses
        ]
        pitch = (active_session or {}).get("pitch")
        consolidated_summary = (
            await asyncio.to_thread(consolidate_assessments, ordered_responses, pitch)
            if ordered_responses
            else ""
        )
        yield {
            "type": "done",
            "responses": ordered_responses,
            "consolidated_summary": consolidated_summary,
        }
    finally:
        cancel_event.set()
        for task in tasks:
            if not task.done():
                task.cancel()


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

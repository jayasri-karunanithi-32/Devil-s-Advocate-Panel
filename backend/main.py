
import asyncio
from typing import Any, Callable, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from Agents.insight import run_insight
from Agents.quant import run_quant
from Agents.verdict import run_verdict
from auth import AuthenticatedUser, get_current_user
from database.sessions import (
    create_user_session,
    delete_agent_chat_messages,
    get_user_session,
    list_user_sessions,
    update_user_session,
)
from services.currency import get_usd_to_inr_rate
from supervisor import (
    SessionAccessError,
    orchestrate_agent_chat,
    orchestrate_panel,
)

app = FastAPI(title="Devil's Advocate Panel API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://devil-s-advocate-panel-jayasri-karunanithi-32.vercel.app",
        "https://devil-s-advocate-panel.vercel.app",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PromptRequest(BaseModel):
    prompt: str
    session_id: Optional[str] = None


class CreateSessionRequest(BaseModel):
    pitch: dict[str, Any]
    messages: list[dict[str, Any]] = []
    maxRounds: int = 4


class UpdateSessionRequest(BaseModel):
    messages: Optional[list[dict[str, Any]]] = None
    currentRound: Optional[int] = None
    status: Optional[str] = None


AGENTS: dict[str, tuple[str, Callable[[str], str]]] = {
    "vc_agent": ("Skeptical VC", run_verdict),
    "finance_agent": ("Financial Analyst", run_quant),
    "market_agent": ("Market Realist", run_insight),
}


async def _invoke_agent(agent_id: str, prompt: str) -> dict[str, str]:
    agent_name, agent_fn = AGENTS[agent_id]
    try:
        answer = await asyncio.to_thread(agent_fn, prompt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "agent_id": agent_id,
        "agent_name": agent_name,
        "answer": answer,
    }


@app.get("/")
def home():
    return {"message": "Devil's Advocate Panel API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/currency/rate")
def currency_rate():
    """Return live USD-to-INR rate if available, or null without inventing one."""
    return {"base": "USD", "target": "INR", "rate": get_usd_to_inr_rate()}


@app.post("/analyze")
async def analyze(
    request: PromptRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt must be a non-empty string.")

    try:
        result = await orchestrate_panel(
            prompt=request.prompt,
            user_id=current_user.id,
            session_id=request.session_id,
            invoke_fn=_invoke_agent,
        )
    except SessionAccessError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "prompt": request.prompt,
        "responses": result["responses"],
        "consolidated_summary": result["consolidated_summary"],
    }


@app.post("/chat/{agent_id}")
async def chat(
    agent_id: str,
    request: PromptRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Invalid agent ID")

    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt must be a non-empty string.")

    try:
        result = await orchestrate_agent_chat(
            agent_id=agent_id,
            prompt=request.prompt,
            user_id=current_user.id,
            session_id=request.session_id,
            invoke_fn=_invoke_agent,
        )
    except SessionAccessError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "agent_id": result["agent_id"],
        "agent_name": result["agent_name"],
        "prompt": request.prompt,
        "answer": result["answer"],
    }


@app.get("/sessions")
def get_sessions(current_user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return {"sessions": list_user_sessions(current_user.id)}
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/sessions/{session_id}")
def get_session(
    session_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        session = get_user_session(current_user.id, session_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": session}


@app.post("/sessions")
def create_session(
    request: CreateSessionRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        session = create_user_session(
            user_id=current_user.id,
            pitch=request.pitch,
            messages=request.messages,
            max_rounds=request.maxRounds,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"session": session}


@app.patch("/sessions/{session_id}")
def patch_session(
    session_id: str,
    request: UpdateSessionRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        session = update_user_session(
            user_id=current_user.id,
            session_id=session_id,
            updates=request.model_dump(exclude_none=True),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": session}


@app.delete("/sessions/{session_id}/chat/{agent_id}")
def delete_agent_chat(
    session_id: str,
    agent_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Invalid agent ID")
    try:
        session = delete_agent_chat_messages(
            user_id=current_user.id,
            session_id=session_id,
            agent_id=agent_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": session}

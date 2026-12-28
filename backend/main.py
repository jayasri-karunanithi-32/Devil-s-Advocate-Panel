
import asyncio
import json
import threading
from typing import Any, Callable, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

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
from services.pdf_report import build_report_filename, generate_evaluation_pdf
from supervisor import (
    SessionAccessError,
    load_session_context,
    orchestrate_agent_chat,
    orchestrate_panel,
    orchestrate_panel_stream,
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


class ReportDimension(BaseModel):
    label: str
    score: int | float


class ReportAgentAssessment(BaseModel):
    agentId: str
    score: int | float
    verdictSummary: str
    keyFindings: list[str] = Field(default_factory=list)


class ReportPdfRequest(BaseModel):
    id: Optional[str] = None
    sessionId: Optional[str] = None
    startupName: str
    industry: str
    overallScore: int | float
    readiness: str
    generatedAt: str = ""
    isMocked: bool = False
    dimensions: list[ReportDimension] = Field(default_factory=list)
    agentAssessments: dict[str, ReportAgentAssessment] = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    majorRisks: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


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


@app.post("/analyze/stream")
async def analyze_stream(
    request: PromptRequest,
    http_request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt must be a non-empty string.")

    try:
        session = (
            load_session_context(current_user.id, request.session_id)
            if request.session_id
            else None
        )
    except SessionAccessError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    stop_event = threading.Event()

    async def event_generator():
        try:
            async for event in orchestrate_panel_stream(
                prompt=request.prompt,
                user_id=current_user.id,
                session_id=request.session_id,
                session=session,
                stop_event=stop_event,
            ):
                if await http_request.is_disconnected():
                    stop_event.set()
                    break
                yield f"data: {json.dumps(event)}\n\n"
        except asyncio.CancelledError:
            stop_event.set()
        finally:
            stop_event.set()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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


@app.post("/sessions/{session_id}/report/pdf")
def download_session_report_pdf(
    session_id: str,
    request: ReportPdfRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Generate and return a formatted PDF for a user-owned Final Evaluation report."""
    try:
        session = get_user_session(current_user.id, session_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    pdf_bytes = generate_evaluation_pdf(request.model_dump())
    filename = build_report_filename(request.startupName)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )

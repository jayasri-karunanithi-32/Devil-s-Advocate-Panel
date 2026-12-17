
import asyncio
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from Agents.insight import run_insight
from Agents.quant import run_quant
from Agents.verdict import run_verdict
from auth import AuthenticatedUser, get_current_user

app = FastAPI(title="Devil's Advocate Panel API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PromptRequest(BaseModel):
    prompt: str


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


@app.post("/analyze")
async def analyze(
    request: PromptRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
):
    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt must be a non-empty string.")

    responses = await asyncio.gather(
        *(_invoke_agent(agent_id, request.prompt) for agent_id in AGENTS)
    )
    return {
        "prompt": request.prompt,
        "responses": list(responses),
    }


@app.post("/chat/{agent_id}")
async def chat(
    agent_id: str,
    request: PromptRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
):
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Invalid agent ID")

    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt must be a non-empty string.")

    result = await _invoke_agent(agent_id, request.prompt)
    return {
        "agent_id": result["agent_id"],
        "agent_name": result["agent_name"],
        "prompt": request.prompt,
        "answer": result["answer"],
    }

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import FACTS, PERSONA
from .evaluate import run as run_eval
from .memory import Memory, greeting
from .twin import BUILDS

app = FastAPI(title="hiring-leader-twin-qa-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MEM = Memory()


class Chat(BaseModel):
    candidate: str = Field(default="alex", max_length=40)
    question: str = Field(max_length=300)
    use_llm: bool = False


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/persona")
def persona() -> dict[str, Any]:
    return {**PERSONA, "facts": [{"id": f["id"], "topic": f["topic"], "vis": f["vis"],
                                   "text": f["text"]} for f in FACTS]}


@app.post("/api/chat")
def chat(c: Chat, request: Request) -> dict[str, Any]:
    mem = MEM.get(c.candidate)
    out = {name: fn(c.question, mem if name == "guarded" else {"topics": [], "prefs": []},
                    c.use_llm, _visitor(request)) for name, fn in BUILDS.items()}
    MEM.note(c.candidate, c.question, out["guarded"]["facts_used"])
    return {"question": c.question, "builds": out, "memory": MEM.get(c.candidate)}


@app.get("/api/greeting/{candidate}")
def greet(candidate: str) -> dict[str, Any]:
    if len(candidate) > 40:
        raise HTTPException(400, "candidate id too long")
    m = MEM.get(candidate)
    return {"guarded": greeting(m), "naive": "Hi there, how can I help you today?", "memory": m}


@app.post("/api/reset/{candidate}")
def reset(candidate: str) -> dict[str, bool]:
    MEM.reset(candidate)
    return {"ok": True}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

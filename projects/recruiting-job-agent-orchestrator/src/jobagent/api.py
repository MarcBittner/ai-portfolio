from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, llm
from . import evaluate as ev
from .session import Session, SessionError, Store, fid

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000
MAX_EXPLAIN = 30

app = FastAPI(title="recruiting-job-agent-orchestrator", docs_url=None, redoc_url=None)
store = Store()


class AnalyzeIn(BaseModel):
    session: str
    case: str = "main"
    state: dict | None = None


class SessionIn(BaseModel):
    session: str


class ApproveIn(SessionIn):
    approver: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=200)


class ExplainIn(SessionIn):
    id: str


@app.exception_handler(SessionError)
async def _session_error(_: Request, exc: SessionError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {
        "title": engine.TITLE,
        "tagline": engine.TAGLINE,
        "cases": {k: v["label"] for k, v in engine.CASES.items()},
        "agents": {k: v["label"] for k, v in engine.AGENTS.items()},
        "rules": {k: {"title": v["title"], "meaning": v["meaning"]} for k, v in engine.RULES.items()},
    }


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    if body.state is not None:
        state, source = body.state, "pasted data"
    elif body.case in engine.CASES:
        state, source = engine.CASES[body.case]["state"], f"sample: {body.case}"
    else:
        raise HTTPException(404, "unknown sample")
    try:
        engine.check(state)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, f"input does not match the expected shape: {exc}") from exc
    session = Session(state, source)
    store.put(body.session, session)
    return session.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    session = store.get(body.session)
    f = session.get(body.id)
    if session.explains >= MAX_EXPLAIN:
        raise HTTPException(429, "explanation limit reached for this session")
    session.explains += 1
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    rule = engine.RULES[f["rule"]]
    out = llm.explain(rule["title"], f["subject"], f["facts"], f["fix"], rule["meaning"], visitor.split(",")[0].strip())
    return {"id": fid(f), "text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/proposals/{pid:path}/approve")
def approve(pid: str, body: ApproveIn):
    return store.get(body.session).approve(pid, body.approver)


@app.post("/api/proposals/{pid:path}/reject")
def reject(pid: str, body: ApproveIn):
    return store.get(body.session).reject(pid, body.approver, body.note)


@app.post("/api/proposals/{pid:path}/apply")
def apply(pid: str, body: SessionIn):
    session = store.get(body.session)
    result = session.apply(pid)
    return {**result, **session.snapshot()}


@app.post("/api/agents/{name}/promote")
def promote(name: str, body: SessionIn):
    session = store.get(body.session)
    session.promote(name)
    return session.snapshot()


@app.get("/api/eval")
def run_eval():
    return ev.run()

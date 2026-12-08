from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm, mcp
from .data import SAMPLES
from .plan import Plan, PlanError
from .policies import RULES, policy_catalog
from .session import Session, SessionError, Store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 500_000
MAX_EXPLAIN = 30

app = FastAPI(title="terraform-policy-review-agent", docs_url=None, redoc_url=None)
store = Store()


class AnalyzeIn(BaseModel):
    session: str
    sample: str = "main"
    plan: dict | None = None


class SessionIn(BaseModel):
    session: str


class ApproveIn(SessionIn):
    approver: str = Field(default="", max_length=80)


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


@app.get("/api/policies")
def policies():
    return {"policies": policy_catalog()}


@app.get("/api/sample/{name}")
def sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    return SAMPLES[name]()


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    if body.plan is not None:
        doc, source = body.plan, "pasted plan"
    elif body.sample in SAMPLES:
        doc, source = SAMPLES[body.sample](), f"sample: {body.sample}"
    else:
        raise HTTPException(404, "unknown sample")
    try:
        session = Session(Plan.parse(doc), source)
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc
    store.put(body.session, session)
    return session.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    session = store.get(body.session)
    prop = session.get(body.id)
    if session.explains >= MAX_EXPLAIN:
        raise HTTPException(429, "explanation limit reached for this session")
    session.explains += 1
    f = prop.finding
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(RULES[f.rule_id].title, f.address, f.facts,
                      len(session.plan.dependents(f.address)), visitor.split(",")[0].strip(),
                      RULES[f.rule_id].meaning)
    return {"id": f.id, "text": out.text, "tier": out.tier, "label": out.label,
            "grounded": out.grounded}


@app.post("/api/proposals/{pid:path}/approve")
def approve(pid: str, body: ApproveIn):
    return store.get(body.session).approve(pid, body.approver).public()


@app.post("/api/proposals/{pid:path}/reject")
def reject(pid: str, body: ApproveIn):
    return store.get(body.session).reject(pid, body.approver).public()


@app.post("/api/proposals/{pid:path}/apply")
def apply(pid: str, body: SessionIn):
    session = store.get(body.session)
    result = session.apply(pid)
    return {**result, **session.snapshot()}


@app.get("/api/eval")
def run_eval():
    return ev.run()


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None,
                             "error": {"code": -32700, "message": "parse error"}})
    if not isinstance(msg, dict):
        return JSONResponse({"jsonrpc": "2.0", "id": None,
                             "error": {"code": -32600, "message": "invalid request"}})
    out = mcp.handle(msg)
    return JSONResponse(out) if out is not None else JSONResponse(None, status_code=202)

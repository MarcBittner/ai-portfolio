from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm
from . import netfilter as nf
from .checks import RULES
from .data import SCENARIOS
from .session import Session, SessionError, Store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000
MAX_EXPLAIN = 30

app = FastAPI(title="network-config-review-agent", docs_url=None, redoc_url=None)
store = Store()


class AnalyzeIn(BaseModel):
    session: str
    scenario: str = "dns-egress"
    config: str | None = Field(default=None, max_length=MAX_BODY)


class SessionIn(BaseModel):
    session: str


class ApproveIn(SessionIn):
    approver: str = Field(default="", max_length=80)


class ExplainIn(SessionIn):
    id: str


class TraceIn(SessionIn):
    src: str = Field(max_length=45)
    dst: str = Field(max_length=45)
    proto: str = Field(default="tcp", pattern="^(tcp|udp)$")
    dport: int = Field(ge=1, le=65535)
    iif: str = Field(default="cni0", max_length=15)


@app.exception_handler(SessionError)
async def _session_error(_: Request, exc: SessionError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(nf.ConfigError)
async def _config_error(_: Request, exc: nf.ConfigError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY + 2000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "guided": s.guided}
                          for s in SCENARIOS.values()],
            "rules": {k: {"title": v[0], "meaning": v[1]} for k, v in RULES.items()}}


@app.get("/api/scenario/{name}")
def scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"id": name, "config": SCENARIOS[name].config}


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    if body.config is not None:
        text, source = body.config, "pasted config"
    elif body.scenario in SCENARIOS:
        text, source = SCENARIOS[body.scenario].config, f"scenario: {body.scenario}"
    else:
        raise HTTPException(404, "unknown scenario")
    session = Session(text, source)
    store.put(body.session, session)
    return session.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/trace")
def trace(body: TraceIn):
    s = store.get(body.session)
    tr = nf.simulate(s.cfg, body.src, body.dst, body.proto, body.dport, body.iif)
    return tr.as_dict()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    session = store.get(body.session)
    prop = session.get(body.id)
    if session.explains >= MAX_EXPLAIN:
        raise HTTPException(429, "explanation limit reached for this session")
    session.explains += 1
    f, rb = prop.finding, prop.fix["rollback"]
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(f.title, RULES[f.rule_id][1], f.subject, f.facts, len(f.intents), len(rb["apply"]),
                      rb["revert_after_seconds"], visitor.split(",")[0].strip())
    return {"id": f.id, "text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/proposals/{pid}/approve")
def approve(pid: str, body: ApproveIn):
    return store.get(body.session).approve(pid, body.approver).public()


@app.post("/api/proposals/{pid}/reject")
def reject(pid: str, body: ApproveIn):
    return store.get(body.session).reject(pid, body.approver).public()


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str, body: SessionIn):
    session = store.get(body.session)
    result = session.apply(pid)
    return {**result, **session.snapshot()}


@app.get("/api/eval")
def run_eval():
    return ev.run()

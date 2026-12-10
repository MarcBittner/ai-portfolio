from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import gate, llm
from .data import SAMPLES
from .intake import IntakeError
from .rules import RULES
from .session import MAX_EXPLAINS, Session, SessionError, Store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="two-cloud-golden-path", docs_url=None, redoc_url=None)
store = Store()


class DraftIn(BaseModel):
    session: str
    sample: str | None = None
    text: str | None = Field(default=None, max_length=5000)


class FixIn(BaseModel):
    session: str
    rule_id: str | None = None


class ApproveIn(BaseModel):
    session: str
    approver: str = Field(default="", max_length=80)


class GateIn(BaseModel):
    change: str = Field(min_length=1, max_length=6000)


class ExplainIn(BaseModel):
    session: str
    rule_id: str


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


@app.get("/api/samples")
def samples():
    return {"samples": [{"id": k, **v} for k, v in SAMPLES.items()]}


@app.post("/api/draft")
def draft(body: DraftIn):
    if body.text:
        text, source = body.text, "your request"
    elif body.sample in SAMPLES:
        text, source = SAMPLES[body.sample]["text"], f"sample: {body.sample}"
    else:
        raise HTTPException(404, "unknown sample")
    try:
        s = Session(text, source)
    except IntakeError as exc:
        raise HTTPException(422, str(exc)) from exc
    store.put(body.session, s)
    return s.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/fix")
def fix(body: FixIn):
    s = store.get(body.session)
    s.fix(body.rule_id)
    return s.snapshot()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    s = store.get(body.session)
    found = next((f for f in s.findings() if f["rule_id"] == body.rule_id), None)
    if found is None:
        raise HTTPException(404, "that finding is not open")
    if s.explains >= MAX_EXPLAINS:
        raise HTTPException(429, "explanation limit reached for this session")
    s.explains += 1
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    rule = RULES[found["rule_id"]]
    out = llm.explain(rule.title, s.spec["name"], found["facts"], rule.fix_text, rule.meaning, visitor.split(",")[0].strip())
    return {"rule_id": found["rule_id"], "text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/approve")
def approve(body: ApproveIn):
    s = store.get(body.session)
    s.approve(body.approver)
    return s.snapshot()


@app.post("/api/provision")
def provision(body: FixIn):
    s = store.get(body.session)
    result = s.provision()
    return {**result, **s.snapshot()}


@app.get("/api/changes")
def changes():
    return {"changes": [{"id": k, **v} for k, v in gate.CHANGES.items()]}


@app.post("/api/gate")
def check_change(body: GateIn):
    return gate.check(body.change)


@app.get("/api/eval")
def run_eval():
    return ev.run()

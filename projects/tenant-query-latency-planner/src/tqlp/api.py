from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm
from .data import KINDS, SAMPLES, generate, validate
from .session import MAX_NOTES, Session, SessionError, Store, verify

STATIC = Path(__file__).parent / "static"
MAX_BODY = 40_000

app = FastAPI(title="tenant-query-latency-planner", docs_url=None, redoc_url=None)
store = Store()


class PlanIn(BaseModel):
    session: str
    sample: str | None = None
    custom: dict | None = None


class SessionIn(BaseModel):
    session: str


class ApproveIn(BaseModel):
    session: str
    approver: str = Field(default="", max_length=80)
    reason: str = Field(default="", max_length=300)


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
    return {"samples": [{"id": k, "title": v["title"], "blurb": v["blurb"]} for k, v in SAMPLES.items()], "example": generate("agent-burst")}


@app.post("/api/plan")
def do_plan(body: PlanIn):
    if body.custom is not None:
        try:
            scn, source = validate(body.custom), "your scenario"
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    elif body.sample in KINDS:
        scn, source = generate(body.sample), f"sample: {body.sample}"
    else:
        raise HTTPException(404, "unknown sample")
    s = Session(scn, source)
    store.put(body.session, s)
    return s.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/verify")
def do_verify(body: SessionIn):
    s = store.get(body.session)
    return verify(s.scn, s.plan)


@app.post("/api/note")
def note(body: SessionIn, request: Request):
    s = store.get(body.session)
    if s.notes >= MAX_NOTES:
        raise HTTPException(429, "change-request limit reached for this session")
    s.notes += 1
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.change_request(s.scn, s.plan, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/approve")
def approve(body: ApproveIn):
    s = store.get(body.session)
    s.approve(body.approver, body.reason)
    return s.snapshot()


@app.post("/api/apply")
def apply(body: SessionIn):
    s = store.get(body.session)
    result = s.apply()
    return {**result, **s.snapshot()}


@app.get("/api/eval")
def run_eval():
    return ev.run()

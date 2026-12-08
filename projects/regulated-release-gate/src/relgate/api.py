from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import agent, evaluate
from .data import SAMPLES
from .pipeline import PEOPLE, GateError, Run, Store, record
from .policies import PlanError

STATIC = Path(__file__).parent / "static"
MAX_BODY = 500_000

app = FastAPI(title="regulated-release-gate", docs_url=None, redoc_url=None)
store = Store()
Session = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


class LoadIn(BaseModel):
    session: str = Session
    sample: str = "clean"
    change: dict | None = None


class SessionIn(BaseModel):
    session: str = Session


class ApproveIn(SessionIn):
    person: str = Field(max_length=40)


@app.exception_handler(GateError)
async def _gate_error(_: Request, exc: GateError):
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
    return {"people": PEOPLE, "samples": {k: v["title"] for k, v in SAMPLES.items()}}


@app.post("/api/load")
def load(body: LoadIn):
    change = body.change if body.change is not None else SAMPLES.get(body.sample)
    if change is None:
        raise GateError("unknown sample", 422)
    if not all(isinstance(change.get(k, ""), str) for k in
               ("id", "title", "author", "description", "rollback", "migration", "drill")) \
            or not isinstance(change.get("scope", []), list):
        raise GateError("change fields must be text, and scope a list", 422)
    try:
        run = Run(change)
    except (PlanError, TypeError, AttributeError, KeyError, IndexError) as exc:
        raise GateError(str(exc) if isinstance(exc, PlanError) else "could not read the plan", 422) from exc
    store.put(body.session, run)
    return run.state()


@app.post("/api/agent")
def run_agent(body: SessionIn, request: Request):
    run = store.get(body.session)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or body.session
    run.agent = agent.review(run, visitor)
    run.log("ops-agent", "drafted", f"summary and drill proposal ({run.agent['summary']['tier']})")
    return {**run.agent, "state": run.state()}


def _act(session: str, action):
    run = store.get(session)
    try:
        action(run)
    except GateError as exc:
        return JSONResponse({"error": exc.message, "state": run.state()}, status_code=exc.status)
    return {"state": run.state()}


@app.post("/api/approve")
def approve(body: ApproveIn):
    return _act(body.session, lambda r: r.approve(body.person))


@app.post("/api/promote")
def promote(body: SessionIn):
    return _act(body.session, lambda r: r.promote())


@app.get("/api/record/{session}")
def evidence(session: str):
    run = store.get(session)
    return PlainTextResponse(record(run, getattr(run, "agent", {}).get("summary")), media_type="text/markdown")


@app.get("/api/eval")
def eval_report():
    return evaluate.evaluate()

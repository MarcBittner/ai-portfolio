from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, llm
from . import evaluate as ev
from .model import MAX_BYTES, PreflightError
from .scenarios import SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="byoc-install-preflight", docs_url=None, redoc_url=None)


class DocIn(BaseModel):
    scenario: str = "regulated-bank"
    text: str | None = Field(default=None, max_length=MAX_BYTES)


class RequestIn(DocIn):
    approver: str = Field(default="", max_length=80)
    plan_hash: str = Field(default="", max_length=64)


@app.exception_handler(PreflightError)
async def _bad(_: Request, exc: PreflightError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(engine.Blocked)
async def _blocked(_: Request, exc: engine.Blocked):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.exception_handler(engine.Stale)
async def _stale(_: Request, exc: engine.Stale):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BYTES + 2000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


def _text(body: DocIn) -> str:
    if body.text is not None:
        return body.text
    if body.scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return SCENARIOS[body.scenario].text


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb} for s in SCENARIOS.values()]}


@app.get("/api/scenario/{name}")
def scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"id": name, "text": SCENARIOS[name].text}


@app.post("/api/review")
def review(body: DocIn):
    return engine.review(_text(body))


@app.post("/api/summary")
def summary(body: DocIn, request: Request):
    facts, template = llm.summary_facts(engine.review(_text(body)))
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(facts, template, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/request-changes")
def request_changes(body: RequestIn):
    return engine.request_changes(_text(body), body.approver, body.plan_hash)


@app.get("/api/eval")
def run_eval():
    return ev.run()

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm
from .data import SCENARIOS
from .engine import ApprovalRequired, Blocked, apply, review
from .model import MAX_BYTES, PlanError

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="multicloud-cell-provisioning-planner", docs_url=None, redoc_url=None)


class DocIn(BaseModel):
    scenario: str = "release-2026-12"
    text: str | None = Field(default=None, max_length=MAX_BYTES)


class ExplainIn(DocIn):
    kind: str = Field(pattern="^(plan|finding)$")
    id: str = ""


class ApplyIn(DocIn):
    target: str = Field(default="proposed", pattern="^(requested|proposed)$")
    approver: str = Field(default="", max_length=80)
    plan_hash: str = Field(default="", max_length=64)


@app.exception_handler(PlanError)
async def _plan_error(_: Request, exc: PlanError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(ApprovalRequired)
async def _approval(_: Request, exc: ApprovalRequired):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(Blocked)
async def _blocked(_: Request, exc: Blocked):
    return JSONResponse({"error": str(exc), "findings": exc.findings}, status_code=409)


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
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "guided": s.guided} for s in SCENARIOS.values()]}


@app.get("/api/scenario/{name}")
def scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"id": name, "text": SCENARIOS[name].text}


@app.post("/api/review")
def do_review(body: DocIn):
    return review(_text(body))


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    rev = review(_text(body))
    if body.kind == "plan":
        facts, template = llm.plan_facts(rev)
        tokens = 90
    else:
        f = next((x for x in rev["findings"] if x["id"] == body.id), None)
        if f is None:
            raise HTTPException(404, "no such finding")
        facts, template = llm.finding_facts(f)
        tokens = 70
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(facts, template, visitor.split(",")[0].strip(), tokens)
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/apply")
def do_apply(body: ApplyIn):
    return apply(_text(body), body.target, body.approver, body.plan_hash)


@app.get("/api/eval")
def run_eval():
    return ev.run()

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import intake as intake_mod
from . import llm
from .data import SCENARIOS
from .engine import review
from .spec import MAX_BYTES, SpecError

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="multicloud-reference-environment-builder", docs_url=None, redoc_url=None)


class DocIn(BaseModel):
    scenario: str = "storefront-api"
    text: str | None = Field(default=None, max_length=MAX_BYTES)


class BriefIn(BaseModel):
    brief: str = Field(max_length=4000)


@app.exception_handler(SpecError)
async def _spec_error(_: Request, exc: SpecError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BYTES + 6000:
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


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "guided": s.guided, "brief": s.brief} for s in SCENARIOS.values()]}


@app.get("/api/scenario/{name}")
def scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"id": name, "text": SCENARIOS[name].text, "brief": SCENARIOS[name].brief}


@app.post("/api/intake")
def do_intake(body: BriefIn, request: Request):
    return intake_mod.intake(body.brief, _visitor(request))


@app.post("/api/review")
def do_review(body: DocIn):
    return review(_text(body))


@app.post("/api/handoff")
def handoff(body: DocIn, request: Request):
    facts, template = llm.handoff_facts(review(_text(body)))
    out = llm.explain(facts, template, _visitor(request), 110)
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.get("/api/eval")
def run_eval():
    return ev.run()

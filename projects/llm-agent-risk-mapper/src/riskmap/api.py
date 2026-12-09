from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agents, coverage, llm, prompts
from . import evaluate as ev
from .scenarios import PROMPTS, SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="llm-agent-risk-mapper", docs_url=None, redoc_url=None)


class ReviewIn(BaseModel):
    scenario: str = "support-triage"
    text: str | None = Field(default=None, max_length=agents.MAX_BYTES)


class ScanIn(BaseModel):
    text: str = Field(max_length=20_000)
    direction: str = Field(default="both", pattern="^(input|output|both)$")


@app.exception_handler(agents.ManifestError)
async def _bad(_: Request, exc: agents.ManifestError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > agents.MAX_BYTES + 2000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "prompt_rules": len(prompts.RULES), "agent_rules": len(coverage.AGENT_RULES)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"agents": [{"id": s.id, "title": s.title, "blurb": s.blurb} for s in SCENARIOS.values()],
            "prompts": [{"id": k, "title": v[0], "direction": v[1], "text": v[2]} for k, v in PROMPTS.items()]}


@app.get("/api/scenario/{name}")
def scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"id": name, "text": SCENARIOS[name].text}


@app.post("/api/review")
def review(body: ReviewIn):
    if body.text is None and body.scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return agents.review(body.text if body.text is not None else SCENARIOS[body.scenario].text)


@app.post("/api/summary")
def summary(body: ReviewIn, request: Request):
    facts, template = llm.summary_facts(review(body))
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(facts, template, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/scan")
def scan(body: ScanIn):
    return prompts.scan(body.text, body.direction)


@app.get("/api/coverage")
def cov():
    return {"owasp": coverage.matrix()}


@app.get("/api/eval")
def run_eval():
    return ev.run()

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, llm, narrative, propose, terraform
from . import scenarios as sc
from .evaluate import run as run_eval

app = FastAPI(title="monitoring-miss-replay-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_cache: dict[str, Any] = {}


class ScnReq(BaseModel):
    scenario: str = Field(default=sc.DEFAULT, max_length=40)
    use_llm: bool = False


class RuleReq(BaseModel):
    scenario: str = Field(default=sc.DEFAULT, max_length=40)
    metric: str = Field(max_length=40)
    threshold: float = Field(ge=0, le=1e6)
    for_min: int = Field(ge=1, le=30)


def _scn(name: str) -> dict[str, Any]:
    if name not in sc.KINDS:
        raise HTTPException(404, "unknown scenario")
    if name not in _cache:
        _cache[name] = sc.build(name)
    return _cache[name]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/scenarios")
def scenarios() -> dict[str, Any]:
    return {"scenarios": sc.listing(), "default": sc.DEFAULT, "metrics": {k: v["label"] for k, v in sc.SIGNALS.items()}}


@app.get("/api/scenario/{name}")
def scenario(name: str) -> dict[str, Any]:
    return _scn(name)


@app.post("/api/analyze")
def analyze(req: ScnReq) -> dict[str, Any]:
    s = _scn(req.scenario)
    a = engine.analyze(s)
    return {**a, "facts": engine.facts(s, a)}


@app.post("/api/propose")
def propose_ep(req: ScnReq, request: Request) -> dict[str, Any]:
    s = _scn(req.scenario)
    out = propose.propose(s, req.use_llm, _visitor(request))
    chosen = out["model_grade"] if out["used"] == "model" else out["code_grade"]
    out["terraform"] = terraform.alarm_hcl(chosen["rule"]) if chosen else ""
    out["chosen"] = chosen
    return out


@app.post("/api/grade")
def grade(req: RuleReq) -> dict[str, Any]:
    s = _scn(req.scenario)
    g = engine.grade(s, {"id": f"proposed-{req.metric}", "metric": req.metric, "threshold": req.threshold, "for_min": req.for_min})
    g["terraform"] = terraform.alarm_hcl(g["rule"]) if g["accepted"] else ""
    return g


@app.post("/api/postmortem")
def postmortem(req: ScnReq, request: Request) -> dict[str, Any]:
    s = _scn(req.scenario)
    a = engine.analyze(s)
    return narrative.write(engine.facts(s, a), req.use_llm, _visitor(request), narrative.brief(s, a))


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "eval" not in _cache:
        _cache["eval"] = run_eval()
    return _cache["eval"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

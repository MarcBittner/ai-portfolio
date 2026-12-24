"""Stateless FastAPI service: the browser holds each visitor's policy settings and sends them in."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, coach, data, engine, export

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="dlp-rollout-desk", version=__version__)


class Config(BaseModel):
    stage: str = "audit"
    min_count: int = Field(default=1, ge=1, le=50)
    min_confidence: int = 65
    exceptions: list[str] = Field(default_factory=list, max_length=8)


class PolicyRequest(BaseModel):
    policy: str
    config: Config = Field(default_factory=Config)
    approver: str = Field(default="", max_length=80)
    rollback: str = Field(default="", max_length=200)


class Portfolio(BaseModel):
    configs: dict[str, Config] = Field(default_factory=dict, max_length=10)


def _known(policy: str) -> None:
    if policy not in engine.BY_ID:
        raise HTTPException(404, "unknown policy")


def _checked(fn, *args):
    try:
        return fn(*args)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "events": len(data.EVENTS)}


@app.get("/api/policies")
def policies() -> dict:
    return {"policies": data.POLICIES, "days": data.DAYS, "stages": engine.STAGE_NAMES}


@app.post("/api/baseline")
def baseline(req: Portfolio) -> dict:
    return _checked(engine.baseline, {k: v.model_dump() for k, v in req.configs.items() if k in engine.BY_ID})


@app.post("/api/evaluate")
def evaluate(req: PolicyRequest) -> dict:
    _known(req.policy)
    cfg = req.config.model_dump()
    out = _checked(engine.gate, req.policy, cfg, req.approver, req.rollback)
    out["powershell"] = export.powershell(req.policy, cfg)
    out["runbook"] = export.runbook(req.policy, cfg, req.approver, req.rollback)
    return out


@app.post("/api/suggest")
def suggest(req: PolicyRequest) -> dict:
    _known(req.policy)
    stage = req.config.stage
    target = "block" if stage in ("override", "block") else "override"
    found = engine.suggest(req.policy, target)
    return {"target": engine.STAGE_NAMES[target], "config": found}


@app.post("/api/coach")
def coaching(req: PolicyRequest, request: Request) -> dict:
    _known(req.policy)
    if req.config.stage not in engine.STAGES:
        raise HTTPException(422, "unknown stage")
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return coach.coach(req.policy, req.config.stage, fwd or (request.client.host if request.client else ""))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

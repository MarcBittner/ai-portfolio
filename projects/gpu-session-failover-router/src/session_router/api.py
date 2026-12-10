from __future__ import annotations

import os
import threading
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, router
from .fleet import POOLS, SCENARIOS, Settings, cold_start, max_per_gpu, observed

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="gpu-session-failover-router", docs_url=None, redoc_url=None)
AUDIT: deque[dict] = deque(maxlen=50)
_lock = threading.Lock()


class ScenarioIn(BaseModel):
    scenario: str = "region-degrades"


class PlanIn(ScenarioIn):
    drain: str = Field(max_length=40)
    warm_spares: int = Field(default=4, ge=0, le=8)
    weights: str = Field(default="node-nvme-cache", pattern="^(object-store|node-nvme-cache|preloaded-snapshot)$")
    per_gpu: int = Field(default=2, ge=1, le=4)


class ApproveIn(PlanIn):
    approver: str = Field(default="", max_length=60)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 4000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _scenario(sid: str):
    if sid not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return SCENARIOS[sid]


def _settings(body: PlanIn) -> Settings:
    return Settings(body.warm_spares, body.weights, body.per_gpu)


def _plan(body: PlanIn) -> dict:
    sc = _scenario(body.scenario)
    verdict = router.gate(sc, body.drain)
    out = {"gate": verdict, "cold_starts": [cold_start(p, body.weights) for p in POOLS],
           "per_gpu_limits": {p.id: max_per_gpu(p) for p in POOLS}}
    if verdict["allowed"] and body.drain != "none":
        out["plan"] = router.plan(sc, body.drain, _settings(body))
        out["compare"] = router.compare(sc, body.drain, _settings(body))
    return out


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "logs": s.logs, "pools": observed(s)} for s in SCENARIOS.values()]}


@app.post("/api/diagnose")
def diagnose(body: ScenarioIn, request: Request):
    sc = _scenario(body.scenario)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    s = llm.diagnose(sc, visitor)
    return {"drain": s.drain, "why": s.why, "source": s.source, "gate": router.gate(sc, s.drain), "rules": llm.rules(sc).drain}


@app.post("/api/plan")
def plan(body: PlanIn):
    return _plan(body)


@app.post("/api/approve")
def approve(body: ApproveIn):
    out = _plan(body)
    if not out["gate"]["allowed"] or "plan" not in out:
        raise HTTPException(409, "there is no allowed move to approve")
    if not body.approver.strip():
        raise HTTPException(409, "type your name: live users are only moved with a named approver")
    p = out["plan"]
    with _lock:
        AUDIT.appendleft({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "approver": body.approver.strip(), "drain": body.drain,
                          "kept": p["kept"], "lost": p["lost"], "settings": f"{body.warm_spares} standby, {body.weights}, {body.per_gpu} per GPU"})
    return {"entries": list(AUDIT)}


@app.get("/api/eval")
def run_eval():
    return evaluate.run()

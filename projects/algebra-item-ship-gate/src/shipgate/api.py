from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate, learner
from .items import SKILLS, generate, verify

app = FastAPI(title="Algebra item ship gate")
STATIC = Path(__file__).parent / "static"
# Benchmark runs are shared and reused so a visitor cannot make the model be called on every click.
_runs: dict[str, tuple[float, dict]] = {}
RUN_TTL = 600.0


class GateRequest(BaseModel):
    candidate: str
    quality_min: float = Field(0.99, ge=0, le=1)
    reliability_min: float = Field(0.95, ge=0, le=1)
    latency_p95_ms_max: float = Field(2000.0, ge=0)
    cost_per_1k_usd_max: float = Field(0.05, ge=0)


class Learner(BaseModel):
    ability: float = Field(0.0, ge=-3, le=3)
    response_seconds: float = Field(14.0, ge=0, le=120)
    answer_changes: int = Field(1, ge=0, le=10)
    scroll_backs: int = Field(0, ge=0, le=10)
    hint_opened: int = Field(0, ge=0, le=1)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/candidates")
def candidates() -> dict:
    return {"candidates": gate.CANDIDATES, "thresholds": gate.THRESHOLDS, "skills": SKILLS}


@app.post("/api/benchmark")
def benchmark(req: GateRequest) -> dict:
    if req.candidate not in gate.CANDIDATES:
        raise HTTPException(404, "unknown candidate")
    cached = _runs.get(req.candidate)
    if not cached or time.time() - cached[0] > RUN_TTL:
        cached = (time.time(), gate.run(req.candidate))
        _runs[req.candidate] = cached
    result = cached[1]
    decision = gate.decide(result["metrics"], req.model_dump(exclude={"candidate"}))
    return {**result, **decision, "age_seconds": int(time.time() - cached[0])}


@app.post("/api/next-item")
def next_item(who: Learner) -> dict:
    signals = who.model_dump(exclude={"ability"})
    rec = learner.recommend(who.ability, signals)
    seed = int(who.response_seconds * 10) + who.answer_changes
    item = generate("v2", rec["next_skill"], seed)
    return {**rec, "item": item.public(), "verifier": verify(item) or ["passed"],
            "models": {k: v["auc"] for k, v in learner.models().items()}}


@app.get("/api/drift")
def drift(latency_shift: float = 0.0) -> dict:
    result = learner.drift(max(-20.0, min(20.0, latency_shift)))
    result["action"] = ("Hold new releases and roll back to the last shipped candidate" if result["status"] == "alarm"
                        else "Keep serving; review at the next run" if result["status"] == "watch" else "Keep serving")
    return result

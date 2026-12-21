from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import drift, gate, rollout
from .estate import IDS, INJECTIONS, STATE

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="release-pipeline-compliance-gate", docs_url=None, redoc_url=None)


class DriftIn(BaseModel):
    active: list[str] = Field(default_factory=list, max_length=10)


class GateIn(BaseModel):
    active: list[str] = Field(default_factory=list, max_length=10)
    waivers: list[str] = Field(default_factory=list, max_length=10)


class RolloutIn(BaseModel):
    strategy: str = Field(max_length=20)
    scenario: str = Field(max_length=20)


@app.exception_handler(drift.DriftError)
@app.exception_handler(rollout.RolloutError)
@app.exception_handler(gate.GateError)
async def _bad(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/estate")
def estate() -> dict:
    return {
        "state": [{"addr": r["addr"], "type": r["type"], "attrs": r["attrs"]} for r in STATE],
        "injections": [{"id": i["id"], "label": i["label"], "severity": i["severity"]} for i in INJECTIONS],
        "default_active": IDS,
        "changes": [{"id": c["id"], "label": c["label"], "severity": c["severity"]} for c in gate.CHANGES],
        "strategies": rollout.STRATEGIES,
        "scenarios": {k: v["label"] for k, v in rollout.SCENARIOS.items()},
    }


@app.post("/api/drift")
def run_drift(body: DriftIn) -> dict:
    return drift.check(body.active)


@app.post("/api/rollout")
def run_rollout(body: RolloutIn) -> dict:
    return rollout.run(body.strategy, body.scenario)


@app.post("/api/gate")
def run_gate(body: GateIn) -> dict:
    return gate.run(body.active, body.waivers)

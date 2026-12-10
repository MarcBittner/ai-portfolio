from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, sim, slo, triage

app = FastAPI(title="Detection lag SLO board")
STATIC = Path(__file__).parent / "static"


class Pick(BaseModel):
    scenario: str


class Fix(Pick):
    fix: str


class Approve(Fix):
    approver: str = Field(min_length=2, max_length=40)


def known(scenario: str, fix: str | None = None) -> None:
    if scenario not in sim.SPECS or (fix is not None and fix not in sim.FIXES):
        raise HTTPException(404, "no such scenario or fix")


@lru_cache(maxsize=64)
def gated(scenario: str, fix: str) -> dict:
    return triage.gate(scenario, fix)


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"key": k, "title": s.title, "blurb": s.blurb} for k, s in sim.SPECS.items()],
            "fixes": [{"key": k, "title": t} for k, t in sim.FIXES.items()]}


@app.post("/api/open")
def open_scenario(body: Pick):
    known(body.scenario)
    run = sim.simulate(body.scenario)
    minute, first = slo.opened_at(run)
    return {"opened": minute, "first": first, "fault_at": sim.FAULT_AT, "now": sim.NOW, "limit": slo.LAG_LIMIT,
            "board": slo.board(run, sim.NOW), "lag": run.lag, "evidence": triage.evidence(body.scenario)}


@app.post("/api/triage")
def run_triage(body: Pick, request: Request):
    known(body.scenario)
    return triage.triage(body.scenario, request.client.host if request.client else "")


@app.post("/api/preview")
def preview(body: Fix):
    known(body.scenario, body.fix)
    return gated(body.scenario, body.fix)


@app.post("/api/apply")
def apply(body: Approve):
    known(body.scenario, body.fix)
    result = gated(body.scenario, body.fix)
    if not result["passes"]:
        raise HTTPException(409, result["reason"])
    return {**result, "review": triage.review(body.scenario, body.fix, body.approver.strip())}

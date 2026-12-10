"""FastAPI service: pipelines, tuning runs, approvals, roadmap notes and the one-page UI.
State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from gamecost import __version__, evaluate, llm, narrate, pipelines
from gamecost.cases import BAD_PROPOSALS
from gamecost.pipelines import Setting
from gamecost.replay import PRICE, Rejected, replay, verify
from gamecost.tuner import tune

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="game-event-cost-slo-desk", version=__version__)
_audit: list[dict] = []
_runs: dict[str, dict] = {}
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _pipeline(name: str) -> pipelines.Pipeline:
    p = pipelines.get(name)
    if not p:
        raise HTTPException(404, f"unknown pipeline {name!r}")
    return p


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "pipelines": len(pipelines.PIPELINES),
            "gateway": llm.configured()}


@app.get("/api/pipelines")
def list_pipelines() -> list[dict]:
    out = []
    for p in pipelines.PIPELINES:
        cur = replay(p, p.current)
        out.append({"name": p.name, "purpose": p.purpose, "events_per_day": p.events_per_day,
                    "freshness_slo_min": p.freshness_slo_min,
                    "completeness_slo": p.completeness_slo, "notes": p.notes,
                    "debug_frac": p.debug_frac, "debug_sampling_ok": p.debug_sampling_ok,
                    "hourly": [round(x) for x in p.hourly()], "current": cur})
    return out


@app.get("/api/prices")
def prices() -> dict:
    return PRICE


class TuneReq(BaseModel):
    pipeline: str
    use_model: bool = False


@app.post("/api/tune")
def run_tune(req: TuneReq, request: Request) -> dict:
    out = tune(_pipeline(req.pipeline), req.use_model, _visitor(request))
    out["id"] = f"r{len(_runs) + 1}"
    out["decision"] = None
    out["note"] = None
    _runs[out["id"]] = out
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


@app.get("/api/bad-proposals")
def bad_proposals() -> list[dict]:
    return BAD_PROPOSALS


class BadReq(BaseModel):
    id: str


@app.post("/api/bad-proposals")
def try_bad(req: BadReq) -> dict:
    bad = next((b for b in BAD_PROPOSALS if b["id"] == req.id), None)
    if not bad:
        raise HTTPException(404, "unknown proposal")
    try:
        verify(_pipeline(bad["pipeline"]), Setting(**bad["proposal"]))
    except Rejected as exc:
        return {**bad, "accepted": False, "reason": str(exc)}
    return {**bad, "accepted": True, "reason": ""}


class Decision(BaseModel):
    run: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decision) -> dict:
    run = _runs.get(d.run)
    if not run or not run["chosen"]:
        raise HTTPException(404, "unknown run or nothing to approve")
    if run["decision"]:
        raise HTTPException(409, "already decided")
    run["decision"] = "approved" if d.approve else "rejected"
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "pipeline": run["pipeline"],
             "decision": run["decision"], "setting": run["pick"]["label"],
             "saving_pct": run["pick"]["saving_pct"], "simulated": True}
    _audit.append(entry)
    return entry


class NoteReq(BaseModel):
    run: str


@app.post("/api/note")
def roadmap_note(req: NoteReq, request: Request) -> dict:
    run = _runs.get(req.run)
    if not run or not run["chosen"]:
        raise HTTPException(404, "unknown run or nothing to describe")
    p = _pipeline(run["pipeline"])
    run["note"] = narrate.note(p, run["current"], run["pick"], _visitor(request))
    return run["note"]


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

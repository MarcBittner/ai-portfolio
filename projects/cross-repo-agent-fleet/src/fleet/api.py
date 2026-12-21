from __future__ import annotations

import threading
from collections import OrderedDict
from itertools import count
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from fleet import __version__, agents, engine, provision, seed
from fleet.reviewers import CHARTERS

app = FastAPI(title="cross-repo-agent-fleet", version=__version__)
STATIC = Path(__file__).parent / "static"
_runs: OrderedDict[int, dict] = OrderedDict()
_ids = count(1)
_gate = threading.BoundedSemaphore(2)


class FleetRequest(BaseModel):
    plan: str = "disjoint"
    seed_defects: bool = True
    review: bool = True
    force: bool = False


class ProvisionRequest(BaseModel):
    fault: str = "none"


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/brief")
def brief() -> dict:
    return {
        "change": seed.CHANGE,
        "repos": {k: sorted(v) for k, v in seed.REPOS.items()},
        "tasks": agents.TASKS,
        "plans": agents.PLANS,
        "reviewers": CHARTERS,
    }


@app.post("/api/fleet/runs")
def run_fleet(req: FleetRequest) -> dict:
    if req.plan not in agents.PLANS:
        raise HTTPException(422, f"plan must be one of {sorted(agents.PLANS)}")
    if not _gate.acquire(blocking=False):
        raise HTTPException(429, "two fleets are already running; try again in a few seconds")
    try:
        rec = engine.execute(req.plan, req.seed_defects, req.review, req.force)
    finally:
        _gate.release()
    rid = next(_ids)
    rec["id"] = rid
    _runs[rid] = rec
    while len(_runs) > 20:
        _runs.popitem(last=False)
    return rec


@app.get("/api/fleet/runs/{rid}")
def get_run(rid: int) -> dict:
    if rid not in _runs:
        raise HTTPException(404, "no such run")
    return _runs[rid]


@app.post("/api/environments")
def provision_env(req: ProvisionRequest) -> dict:
    if req.fault not in provision.FAULTS:
        raise HTTPException(422, f"fault must be one of {sorted(provision.FAULTS)}")
    return provision.provision(req.fault)

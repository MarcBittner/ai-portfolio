import os
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import llm
from .agents import AGENTS
from .data import HOSPITALS
from .evals import run_checks
from .runtime import Refused, approve, run
from .tools import REGISTRY

app = FastAPI(title="Pharmacy agent runtime")
RUNS: OrderedDict[str, dict] = OrderedDict()
BAD_REPLY = "file_price_dispute"


class RunRequest(BaseModel):
    agent: str
    hospital: str
    bad_reply: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog() -> dict:
    return {
        "hospitals": [{"key": k, "name": h["name"], "beds": h["beds"], "agents": h["agents"]}
                      for k, h in HOSPITALS.items()],
        "agents": [{"key": a.key, "name": a.name, "product": a.product, "goal": a.goal,
                    "tools": [*a.reads, a.write]} for a in AGENTS.values()],
        "tools": [{"name": t.name, "description": t.description, "writes": t.writes,
                   "used_by": [a.name for a in AGENTS.values() if t.name in (*a.reads, a.write)]}
                  for t in REGISTRY.values()],
    }


@app.post("/api/runs")
def create_run(req: RunRequest) -> dict:
    if req.agent not in AGENTS or req.hospital not in HOSPITALS:
        raise HTTPException(404, "unknown agent or hospital")
    result = run(req.agent, req.hospital, llm.complete, forced_reply=BAD_REPLY if req.bad_reply else None)
    RUNS[result["id"]] = result
    while len(RUNS) > 200:
        RUNS.popitem(last=False)
    return result


@app.post("/api/runs/{run_id}/approve")
def approve_run(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "run not found, start it again")
    try:
        return approve(RUNS[run_id], "you")
    except Refused as why:
        raise HTTPException(409, str(why)) from why


@app.get("/api/checks")
def checks() -> dict:
    rows = run_checks()
    return {"passed": sum(r["passed"] for r in rows), "total": len(rows), "rows": rows}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))

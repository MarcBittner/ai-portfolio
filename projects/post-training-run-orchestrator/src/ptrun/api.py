from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import sim

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
MAX_RUNS = 40

app = FastAPI(title="post-training-run-orchestrator", docs_url=None, redoc_url=None)
sessions: OrderedDict[str, OrderedDict[str, dict]] = OrderedDict()


class RunIn(BaseModel):
    session: str = Field(max_length=64)
    mode: str = "rl"
    steps: int = 60
    overlap: bool = False
    checkpoint_every: int = 0
    fault: str = "none"
    fault_step: int = 42
    seed: int = 7


class RunRef(BaseModel):
    session: str = Field(max_length=64)
    run_id: str = Field(max_length=16)


def runs(session: str) -> OrderedDict[str, dict]:
    r = sessions.pop(session, None)
    if r is None:
        r = OrderedDict()
    sessions[session] = r
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    return r


def config(body: RunIn) -> sim.Config:
    cfg = sim.Config(**body.model_dump(exclude={"session"}))
    try:
        cfg.check()
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return cfg


def brief(r: dict) -> dict:
    keys = ("run_id", "config", "wall_seconds", "goodput_utilization", "recomputed_steps", "final_metric", "series_hash", "dataset")
    return {k: r[k] for k in keys}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/run")
def run(body: RunIn) -> dict:
    result = sim.run(config(body))
    store = runs(body.session)
    store[result["run_id"]] = result
    while len(store) > MAX_RUNS:
        store.popitem(last=False)
    return result


@app.post("/api/sweep")
def sweep(body: RunIn) -> dict:
    cfg = config(body)
    rows = sim.checkpoint_sweep(cfg)
    best = min(rows, key=lambda r: r["wall_seconds"])
    return {"rows": rows, "best": best["checkpoint_every"], "fault": cfg.fault}


@app.post("/api/replay")
def replay(body: RunRef) -> dict:
    old = runs(body.session).get(body.run_id)
    if old is None:
        raise HTTPException(404, "unknown run")
    again = sim.run(sim.Config(**old["config"]))
    return {
        "run_id": body.run_id,
        "identical": again["series_hash"] == old["series_hash"] and again["wall_seconds"] == old["wall_seconds"],
        "series_hash": again["series_hash"],
        "wall_seconds": again["wall_seconds"],
    }


@app.get("/api/runs")
def list_runs(session: str) -> dict:
    return {"runs": [brief(r) for r in runs(session).values()]}


@app.get("/api/registry")
def registry(session: str) -> dict:
    models = []
    for r in runs(session).values():
        parent = None
        for c in r["checkpoints"]:
            version = f"{r['run_id']}/step-{c['step']}"
            models.append(
                {"version": version, "parent": parent, "run": r["run_id"], "dataset": r["dataset"], "mode": r["config"]["mode"], "step": c["step"]}
            )
            parent = version
    datasets = sorted({m["dataset"] for m in models})
    return {"datasets": datasets, "models": models}


@app.get("/api/compare")
def compare(session: str, a: str, b: str) -> dict:
    store = runs(session)
    if a not in store or b not in store:
        raise HTTPException(404, "unknown run")
    x, y = store[a], store[b]
    diff = {k: {"a": x["config"][k], "b": y["config"][k]} for k in x["config"] if x["config"][k] != y["config"][k]}
    return {
        "config_diff": diff,
        "wall_seconds": {"a": x["wall_seconds"], "b": y["wall_seconds"]},
        "turnaround_change": round(1 - y["wall_seconds"] / x["wall_seconds"], 3),
        "goodput": {"a": x["goodput_utilization"], "b": y["goodput_utilization"]},
        "same_curve": x["series_hash"] == y["series_hash"],
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

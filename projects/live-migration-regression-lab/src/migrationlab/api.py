from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import paper, perf, races
from .builds import BUILDS
from .builds import BY_ID as BUILD

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Live migration regression lab")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {
        "builds": [{"id": b.id, "label": b.label, "dirty_tracking": b.dirty_tracking}
                   for b in BUILDS],
        "workloads": [{"id": w.id, "title": w.title, "why": w.why} for w in perf.WORKLOADS],
        "cases": [{"id": c.id, "title": c.title, "subsystem": c.subsystem, "detail": c.detail}
                  for c in races.CASES],
    }


def _build(build_id: str):
    if build_id not in BUILD:
        raise HTTPException(404, "unknown build")
    return BUILD[build_id]


@app.get("/api/matrix")
def matrix() -> dict:
    return {"cases": [c.id for c in races.CASES], "rows": races.matrix(BUILDS)}


@app.get("/api/race/{case_id}/{build_id}")
def race(case_id: str, build_id: str) -> dict:
    if case_id not in races.CASE_BY_ID:
        raise HTTPException(404, "unknown case")
    return races.explore(case_id, _build(build_id))


@app.get("/api/perf/{workload_id}/{build_id}")
def perf_run(workload_id: str, build_id: str) -> dict:
    if workload_id not in perf.BY_ID:
        raise HTTPException(404, "unknown workload")
    return perf.measure(perf.BY_ID[workload_id], _build(build_id))


@app.get("/api/paper/{workload_id}/{build_id}/{case_id}")
def design_paper(workload_id: str, build_id: str, case_id: str) -> dict:
    if workload_id not in perf.BY_ID or case_id not in races.CASE_BY_ID:
        raise HTTPException(404, "unknown workload or case")
    _build(build_id)
    return paper.write(build_id, workload_id, case_id)

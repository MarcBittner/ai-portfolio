from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import live, llm, registry, service
from .catalog import CODES, SLICES
from .clusters import clusters
from .extract import PRODUCTION_DEFAULT, VERSIONS
from .judge import calibration
from .metrics import run_case

app = FastAPI(title="clinical-note-coding-evals", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _version(v: str) -> str:
    if v not in VERSIONS:
        raise HTTPException(404, f"unknown prompt version {v}")
    return v


class VersionReq(BaseModel):
    version: str


class ClusterReq(BaseModel):
    version: str
    cluster: str


class GateReq(BaseModel):
    candidate: str
    baseline: str | None = None


class LiveReq(BaseModel):
    case_id: str
    version: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    cs = service.cases()
    return {"production": registry.production(), "default_production": PRODUCTION_DEFAULT, "cases": len(cs), "added": sum(1 for c in cs if c.get("added")),
            "slices": SLICES, "codes": CODES, "judge": calibration(), "llm_gateway": llm.enabled(),
            "versions": [{"id": v.id, "summary": v.summary, "prompt": live.system_prompt(v.id)} for v in VERSIONS.values()],
            "history": registry.history()}


@app.post("/api/eval")
def eval_ep(req: VersionReq) -> dict[str, Any]:
    rep = service.report(_version(req.version))
    stored = service.stored_check()
    registry.record(req.version, "eval", {"f1": rep["overall"]["f1"], "cases": rep["cases"]})
    slim = [{k: r[k] for k in ("id", "slice", "pass", "tp", "fp", "fn", "added")} for r in rep["results"]]
    return {**{k: v for k, v in rep.items() if k != "results"}, "results": slim, "stored": stored,
            "clusters": [{k: c[k] for k in ("id", "label", "count", "codes", "slices", "hint")} for c in clusters(rep)]}


@app.get("/api/case/{case_id}")
def case_ep(case_id: str, version: str) -> dict[str, Any]:
    case = next((c for c in service.cases() if c["id"] == case_id), None)
    if case is None:
        raise HTTPException(404, "unknown case")
    return run_case(case, _version(version))


@app.get("/api/clusters")
def clusters_ep(version: str) -> list[dict[str, Any]]:
    return clusters(service.report(_version(version)))


@app.post("/api/clusters/add")
def add_cluster(req: ClusterReq) -> dict[str, Any]:
    _version(req.version)
    try:
        case = service.add_cluster_case(req.version, req.cluster)
    except KeyError:
        raise HTTPException(404, "unknown cluster") from None
    return {"case": case, "cases_total": len(service.cases())}


@app.post("/api/gate")
def gate_ep(req: GateReq) -> dict[str, Any]:
    _version(req.candidate)
    return service.run_gate(req.candidate, _version(req.baseline) if req.baseline else None)


@app.post("/api/promote")
def promote_ep(req: VersionReq) -> JSONResponse:
    out = service.promote(_version(req.version))
    return JSONResponse(out, status_code=200 if out["promoted"] else 409)


@app.post("/api/reset")
def reset_ep() -> dict[str, Any]:
    registry.reset()
    return {"production": registry.production()}


@app.post("/api/live")
def live_ep(req: LiveReq, request: Request) -> dict[str, Any]:
    case = next((c for c in service.cases() if c["id"] == req.case_id), None)
    if case is None:
        raise HTTPException(404, "unknown case")
    version = _version(req.version)
    out = live.run(version, case["sentences"], _visitor(request))
    graded = None if out["codes"] is None else run_case(case, version, {"codes": out["codes"], "held": out["held"], "source": out["source"]})
    return {**out, "graded": graded, "version": version}


@app.get("/api/report")
def report_ep() -> dict[str, Any]:
    return service.stored_report()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

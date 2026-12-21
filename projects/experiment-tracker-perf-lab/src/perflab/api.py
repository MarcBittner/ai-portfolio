import json
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import bench, conclusions, metrics, store, tracing

app = FastAPI(title="experiment-tracker-perf-lab")
STATIC = Path(__file__).parent / "static"
OPS = Path(__file__).resolve().parents[2] / "ops"
_gate = threading.Lock()
_latest: dict[str, list[float]] = {}


class Compare(BaseModel):
    candidate: str = "dropped-index"
    reps: int = 5


class Sweep(BaseModel):
    variant: str = "main"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/variants")
def variants():
    return store.VARIANTS


@app.post("/api/compare")
def compare(body: Compare):
    if not conclusions.known(body.candidate) or body.candidate == "main":
        raise HTTPException(400, "unknown candidate")
    reps = max(3, min(body.reps, 8))
    if not _gate.acquire(timeout=30):
        raise HTTPException(429, "another run is in progress")
    try:
        res = bench.ab("main", body.candidate, reps=reps)
        trace = (
            tracing.trace_op(body.candidate, conclusions.trace_kind(body.candidate))
            if res["verdict"] == "fail"
            else None
        )
    finally:
        _gate.release()
    _latest["main"] = res.pop("base_latencies_ms")
    _latest[body.candidate] = res.pop("cand_latencies_ms")
    res["trace"] = trace
    res["conclusion"] = conclusions.conclusion(body.candidate, res, trace)
    return res


@app.post("/api/sweep")
def sweep(body: Sweep):
    if body.variant not in store.VARIANTS:
        raise HTTPException(400, "unknown variant")
    if not _gate.acquire(timeout=30):
        raise HTTPException(429, "another run is in progress")
    try:
        return bench.sweep(body.variant)
    finally:
        _gate.release()


@app.get("/api/trace")
def trace(variant: str = "main", kind: str = "read"):
    if variant not in store.VARIANTS or kind not in ("read", "write"):
        raise HTTPException(400, "unknown variant or kind")
    with _gate:
        return tracing.trace_op(variant, kind)


@app.get("/metrics", response_class=PlainTextResponse)
def prom():
    return metrics.exposition(_latest)


@app.get("/api/ci")
def ci():
    return {
        "workflow": (OPS / "perf-gate.yml").read_text(),
        "dashboard": json.loads((OPS / "grafana-dashboard.json").read_text()),
    }

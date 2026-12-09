from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, narrate, pipeline

app = FastAPI(title="trade-export-reconciliation-runs")
registry = pipeline.Registry()
STATIC = Path(__file__).parent / "static"
MAX_CHARS = 2_000_000
_heavy = threading.Lock()


class RunRequest(BaseModel):
    blotter: str = Field(max_length=MAX_CHARS)
    broker: str = Field(max_length=MAX_CHARS)
    use_model: bool = True


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples/{name}")
def sample(name: str):
    if name not in pipeline.SAMPLES:
        raise HTTPException(404, "unknown sample")
    data = pipeline.sample_inputs(name)
    return {"title": pipeline.SAMPLES[name]["title"], "blotter": data["blotter"],
            "broker": data["broker"]}


@app.post("/api/runs")
def create_run(body: RunRequest, request: Request, job: str = "adhoc"):
    try:
        report = pipeline.run(body.blotter, body.broker, body.use_model, _visitor(request),
                              job[:40])
    except pipeline.BadInput as exc:
        raise HTTPException(422, str(exc)) from exc
    return registry.add(report)


@app.get("/api/runs")
def runs():
    keys = ("id", "job", "at", "status", "duration_ms", "parity", "stats")
    return [{**{k: r[k] for k in keys},
             "inputs": {n: i["sha256"] for n, i in r["inputs"].items()},
             "mapped_by": r["mappings"]["broker"]["source"]}
            for r in reversed(registry.runs)]


@app.post("/api/runs/{run_id}/summary")
def summary(run_id: int, request: Request, use_model: bool = True):
    report = next((r for r in registry.runs if r["id"] == run_id), None)
    if report is None:
        raise HTTPException(404, "run not in history")
    return narrate.narrate(report, use_model, _visitor(request))


@lru_cache(maxsize=1)
def _eval():
    return evaluate.evaluate()


@app.get("/api/eval")
def eval_report():
    return _eval()


@lru_cache(maxsize=1)
def _bench():
    return pipeline.benchmark(50_000)


@app.get("/api/benchmark")
def bench():
    with _heavy:
        return _bench()

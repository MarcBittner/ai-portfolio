import os
import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kpool import __version__, advisor, evaluation, gateway, sim, traces
from kpool.kernels import Pool, PoolFull

STATIC = Path(__file__).parent / "static"
POOL = Pool(max_kernels=int(os.environ.get("KPOOL_MAX", "5")), idle_ttl_s=float(os.environ.get("KPOOL_TTL_S", "30")))
COUNTERS = {"cells": 0, "replays": 0, "advice": 0, "model_calls": 0}
JOBS: dict[str, dict] = {}
_lock = threading.Lock()
SAMPLE_CELLS = [
    {"label": "Set a variable", "code": "x = 41"},
    {"label": "Use it", "code": "x + 1"},
    {"label": "Allocate 1 GB", "code": "b = bytearray(10**9)"},
    {"label": "Open a socket", "code": "import socket; socket.create_connection(('example.com', 80))"},
    {"label": "Infinite loop", "code": "while True: pass"},
    {"label": "Write outside scratch", "code": "open('/etc/motd', 'w')"},
]

app = FastAPI(title="notebook-kernel-pool-tuner", version=__version__)


class ReplayIn(BaseModel):
    trace: str
    idle_ttl_min: int = Field(ge=1, le=60)
    warm_pool: int = Field(ge=0, le=10)
    mem_limit_mb: int = Field(ge=256, le=4096)


class AdviseIn(BaseModel):
    trace: str
    use_model: bool = False
    reply: str | None = Field(default=None, max_length=300)


class CellIn(BaseModel):
    user: str = Field(pattern=r"^[A-Za-z0-9]{4,16}$")
    code: str = Field(min_length=1, max_length=2000)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _trace(name: str) -> str:
    if name not in traces.TRACES:
        raise HTTPException(404, "unknown trace")
    return name


def _ask(job: str, trace: str, visitor: str) -> None:
    system, prompt = advisor.build_prompt(trace)
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=40)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}. The code's best replayed policy is shown instead."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"], "raw": g["text"]}
    if g["tier"] == "offline":
        JOBS[job] = meta | {"used": False, "note": "The gateway answered from its offline tier (no language model), so there is no proposal to judge; the code's best replayed policy is shown."}
        return
    JOBS[job] = meta | {"used": True, "result": advisor.judge(trace, advisor.parse(g["text"]), f"model ({g['tier']})")}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "traces": len(traces.TRACES)}


@app.get("/api/state")
def state() -> dict:
    return {"traces": {k: v["blurb"] for k, v in traces.TRACES.items()}, "today": sim.TODAY, "slo": sim.SLO,
            "bounds": sim.BOUNDS, "samples": SAMPLE_CELLS, "gateway": bool(gateway.URL),
            "pool": POOL.snapshot()["limits"]}


@app.post("/api/replay")
def replay(body: ReplayIn) -> dict:
    with _lock:
        COUNTERS["replays"] += 1
    t = _trace(body.trace)
    return sim.evaluate(t, sim.clamp(body.model_dump())) | {"today": sim.evaluate(t, sim.Policy(**sim.TODAY)), "optimum": sim.optimum(t)}


@app.post("/api/advise")
def advise(body: AdviseIn, request: Request) -> dict:
    t = _trace(body.trace)
    with _lock:
        COUNTERS["advice"] += 1
    if body.reply is not None:
        return {"result": advisor.judge(t, advisor.parse(body.reply), "pasted reply")}
    if not body.use_model:
        return {"result": advisor.judge(t, sim.optimum(t)["policy"], "code search")}
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_ask, args=(job, t, _visitor(request)), daemon=True).start()
    return {"job": job, "fallback": advisor.judge(t, sim.optimum(t)["policy"], "code search")}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.post("/api/kernel/run")
def kernel_run(body: CellIn) -> dict:
    with _lock:
        COUNTERS["cells"] += 1
    try:
        return POOL.run(body.user, body.code)
    except PoolFull as e:
        raise HTTPException(429, str(e)) from e


@app.get("/api/kernel/state")
def kernel_state() -> dict:
    return POOL.snapshot()


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluation.evaluate()


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | POOL.snapshot()["counts"] | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

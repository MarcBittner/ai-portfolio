from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import analysis, summarise
from .envs import DOMAINS, domain_version
from .jobs import Platform
from .registry import Registry
from .trainer import DATASET_ID, EVAL_SEEDS, PRESETS

STATIC = Path(__file__).parent / "static"
platform = Platform(Registry(os.environ.get("REGISTRY_PATH", ":memory:")))


@asynccontextmanager
async def lifespan(_: FastAPI):
    platform.start()
    if os.environ.get("PRELOAD", "1") == "1" and not platform.reg.list_runs():
        platform.preload()
    yield


app = FastAPI(title="rl-env-platform", version="0.1.0", lifespan=lifespan)
summary_lock = threading.Lock()


class JobIn(BaseModel):
    domain: str
    preset: str
    seed: int = Field(7, ge=0, le=10**6)
    episodes: int | None = Field(None, ge=1, le=6000)
    inject_failure: bool = False
    force: bool = False


class SummariseIn(BaseModel):
    a: str
    b: str


def _run(rid: str) -> dict:
    run = platform.reg.get_run(rid)
    if not run:
        raise HTTPException(404, f"no run {rid}")
    return run


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "runs": len(platform.reg.list_runs()), "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/domains")
def domains():
    return [{"name": d.name, "description": d.description, "slices": d.slices,
             "actions": d.action_names, "version": domain_version(d.name),
             "presets": PRESETS[d.name], "eval": {"dataset": DATASET_ID, "episodes_per_slice": len(EVAL_SEEDS)}}
            for d in DOMAINS.values()]


@app.get("/api/runs")
def runs():
    return platform.reg.list_runs()


@app.get("/api/runs/{rid}")
def run(rid: str):
    return _run(rid)


@app.post("/api/runs/{rid}/reproduce")
def reproduce(rid: str):
    _run(rid)
    return platform.reproduce(rid)


@app.get("/api/jobs")
def jobs():
    return platform.reg.list_jobs()


@app.post("/api/jobs", status_code=202)
def submit(body: JobIn):
    try:
        jid = platform.submit(body.model_dump(exclude_none=True))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"job": jid}


@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = platform.reg.get_job(jid)
    if not j:
        raise HTTPException(404, f"no job {jid}")
    return j


@app.get("/api/compare")
def compare(a: str, b: str):
    try:
        return analysis.compare(_run(a), _run(b))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/gate")
def gate(reference: str, candidate: str):
    try:
        return analysis.gate(_run(reference), _run(candidate))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/summarise")
def summarise_runs(body: SummariseIn, request: Request):
    try:
        cmp = analysis.compare(_run(body.a), _run(body.b))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    with summary_lock:
        out = summarise.summarise(cmp, _visitor(request))
    key = f"{out['source']}/{out['tier'] or 'none'}"
    platform.stats["summaries"][key] = platform.stats["summaries"].get(key, 0) + 1
    return out


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    s = platform.stats
    states = {}
    for j in platform.reg.list_jobs():
        states[j["state"]] = states.get(j["state"], 0) + 1
    out = ["# TYPE rlenv_jobs gauge"]
    out += [f'rlenv_jobs{{state="{k}"}} {v}' for k, v in sorted(states.items())]
    out += ["# TYPE rlenv_job_retries_total counter", f"rlenv_job_retries_total {s['retries']}",
            "# TYPE rlenv_job_dedup_total counter", f"rlenv_job_dedup_total {s['deduped']}",
            "# TYPE rlenv_train_seconds_total counter", f"rlenv_train_seconds_total {s['seconds']:.3f}",
            "# TYPE rlenv_queue_depth gauge", f"rlenv_queue_depth {platform.q.qsize()}",
            "# TYPE rlenv_runs gauge", f"rlenv_runs {len(platform.reg.list_runs())}",
            "# TYPE rlenv_summaries_total counter"]
    out += [f'rlenv_summaries_total{{source_tier="{k}"}} {v}' for k, v in sorted(s["summaries"].items())]
    return "\n".join(out) + "\n"


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, providers
from . import pipeline as pl
from .corpus import BY_ID, DOCS, LIVE_SET

app = FastAPI(title="litigation-batch-review-pipeline", version="0.1.0")
STATIC = Path(__file__).parent / "static"
JOBS: dict[str, tuple[pl.Job, pl.Cache]] = {}
LOCK = threading.Lock()
MAX_JOBS = 40
_eval: dict[str, Any] = {}


class RunReq(BaseModel):
    job: str = Field(default="demo", max_length=24)
    chaos: str = Field(default="calm", max_length=10)
    mode: str = Field(default="sim", max_length=4)
    stop_after: int | None = Field(default=None, ge=1, le=200)
    guardrails: bool = True
    dead_only: bool = False


class JobReq(BaseModel):
    job: str = Field(default="demo", max_length=24)


def _job(name: str) -> tuple[pl.Job, pl.Cache]:
    name = re.sub(r"[^A-Za-z0-9_-]", "", name) or "demo"
    if name not in JOBS:
        if len(JOBS) >= MAX_JOBS:
            JOBS.pop(next(iter(JOBS)))
        JOBS[name] = (pl.Job(name), pl.Cache())
    return JOBS[name]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _docs(mode: str):
    return [BY_ID[i] for i in LIVE_SET] if mode == "live" else DOCS


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/docs")
def docs() -> dict[str, Any]:
    return {"docs": [{"id": d.id, "subject": d.subject, "sender": d.sender, "chars": len(d.body), "truth": d.label} for d in DOCS],
            "live_set": LIVE_SET, "chaos": list(providers.CHAOS), "chunk_chars": pl.CHUNK_CHARS}


@app.get("/api/doc/{doc_id}")
def doc(doc_id: str) -> dict[str, Any]:
    d = BY_ID.get(doc_id)
    if d is None:
        raise HTTPException(404, "unknown document")
    return {"id": d.id, "text": d.text}


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict[str, Any]:
    if req.chaos not in providers.CHAOS or req.mode not in ("sim", "live"):
        raise HTTPException(422, "unknown chaos profile or mode")
    if req.mode == "live" and not llm.enabled():
        raise HTTPException(503, "no model gateway configured on this host")
    with LOCK:
        job, cache = _job(req.job + ("-live" if req.mode == "live" else ""))
        ds = _docs(req.mode)
        only = set(job.dead) if req.dead_only else None
        s = pl.run(job, ds, cache, req.chaos, req.mode, req.stop_after, req.guardrails,
                   _visitor(request), only)
        return {"summary": s, "items": pl.results(job, ds)}


@app.post("/api/reset")
def reset(req: JobReq) -> dict[str, str]:
    with LOCK:
        for suffix in ("", "-live"):
            JOBS.pop(re.sub(r"[^A-Za-z0-9_-]", "", req.job) + suffix, None)
    return {"ok": "reset"}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval:
        _eval["r"] = evaluate.run()
    return _eval["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

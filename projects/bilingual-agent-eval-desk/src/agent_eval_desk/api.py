from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="bilingual-agent-eval-desk")
STORE = core.TraceStore()
STATIC = Path(__file__).parent / "static"

SIM_MESSAGES = [m for _, m, _, _ in core.CASES]


class Ask(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    model: str = "template-v1"


class Bench(BaseModel):
    models: list[str] = ["template-v1", "echo-v0"]


class Sim(BaseModel):
    model: str = "template-v1"
    n: int = Field(default=12, ge=1, le=40)


def _model(mid: str) -> str:
    if mid not in core.MODELS:
        raise HTTPException(404, f"unknown model {mid}")
    return mid


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/models")
def models():
    return [{"id": m.id, "summary": m.summary, "live": m.live, "price_per_1k_tokens": m.price_per_1k_tokens}
            for m in core.MODELS.values()]


@app.get("/api/cases")
def cases():
    return [{"id": c, "message": m, "red_flag": r} for c, m, _, r in core.CASES]


@app.post("/api/ask")
def ask(body: Ask):
    return asdict(core.run_agent(body.message, _model(body.model), STORE))


@app.post("/api/benchmark")
def benchmark(body: Bench):
    for m in body.models:
        _model(m)
    return core.benchmark(body.models)


@app.post("/api/simulate")
def simulate(body: Sim):
    _model(body.model)
    for i in range(body.n):
        core.run_agent(SIM_MESSAGES[i % len(SIM_MESSAGES)], body.model, STORE)
    return {"sent": body.n, "model": body.model}


@app.get("/api/traces")
def traces(after: int = 0):
    return [asdict(t) for t in STORE.since(after)]


@app.get("/api/metrics")
def metrics():
    return core.metrics(STORE)


@app.get("/api/stream")
async def stream(after: int = 0):
    async def gen():
        last = after
        for _ in range(600):
            new = STORE.since(last)
            for t in new:
                last = t.id
                yield f"data: {json.dumps(asdict(t))}\n\n"
            if not new:
                yield ": keepalive\n\n"
            await asyncio.sleep(0.5)
    return StreamingResponse(gen(), media_type="text/event-stream")

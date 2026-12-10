from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import quality
from .crawler import crawl
from .diagnose import diagnose
from .evaluate import evaluate_async

app = FastAPI(title="Polite crawl quality board")
INDEX = Path(__file__).parent / "static" / "index.html"
# Bounds concurrent crawls so a burst of visitors cannot distort each other's timing.
SLOTS = asyncio.Semaphore(3)


class Trace(BaseModel):
    wire: list[str] = Field(min_length=1, max_length=12)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/crawl")
async def run_crawl(polite: bool = True, workers: int = Query(8, ge=1, le=16), queue_size: int = Query(5, ge=1, le=50)):
    async with SLOTS:
        result = await crawl(polite, workers=workers, queue_size=queue_size, tick=0.03)
    result["quality"] = quality.report(result.pop("records"))
    return result


@app.post("/api/diagnose")
def post_diagnose(trace: Trace, x_session: str = Header("anon")):
    if any(len(line) > 200 for line in trace.wire):
        raise HTTPException(422, "trace line too long")
    return diagnose(trace.wire, visitor=x_session)


@app.get("/api/eval")
async def get_eval():
    async with SLOTS:
        return await evaluate_async(tick=0.03)

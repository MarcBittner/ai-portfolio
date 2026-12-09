from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import memo as memos
from .bench import BY_KEY, TIER_NAMES, run_all
from .place import RATES, place
from .tiers import Tiers

STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
STATE: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    STATE["tiers"] = Tiers()
    STATE["report"] = run_all(STATE["tiers"])
    yield


app = FastAPI(title="tiered-workload-placement-bench", lifespan=lifespan)


class SloIn(BaseModel):
    slo: dict[str, float] = Field(default_factory=dict)


class DescribeIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "local"


def view(slo: dict[str, float] | None = None) -> dict:
    report = STATE["report"]
    rows = place(report, slo)
    return {"rows": report["rows"], "tiers": TIER_NAMES, "rates": RATES,
            "isolation": report["isolation"], "placement": rows}


@app.get("/health")
def health() -> dict:
    return {"ok": "report" in STATE}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/report")
def report() -> dict:
    return view()


@app.post("/api/benchmark")
def rerun() -> dict:
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "a benchmark is already running")
    try:
        STATE["report"] = run_all(STATE["tiers"])
    finally:
        LOCK.release()
    return view()


@app.post("/api/place")
def replace(body: SloIn) -> dict:
    bad = [k for k in body.slo if k not in BY_KEY]
    if bad or any(v <= 0 for v in body.slo.values()):
        raise HTTPException(422, "unknown workload or non-positive target")
    return view(body.slo)


@app.post("/api/memo")
def memo(body: SloIn, request: Request) -> dict:
    rows = place(STATE["report"], body.slo)
    return memos.memo(STATE["report"], rows, visitor(request))


@app.post("/api/describe")
def describe(body: DescribeIn, request: Request) -> dict:
    got = memos.classify(body.text, visitor(request))
    row = next(r for r in place(STATE["report"]) if r["key"] == got["key"])
    return {"match": got, "row": row}

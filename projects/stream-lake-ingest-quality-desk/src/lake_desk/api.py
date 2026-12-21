from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .lakesql import CANNED, run_select
from .pipeline import Pipeline
from .stream import Stream

app = FastAPI(title="stream-lake-ingest-quality-desk")
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()
_p: list[Pipeline] = []


def _reset() -> None:
    _p[:] = [Pipeline(Stream())]


_reset()


class Produce(BaseModel):
    n: int = Field(2000, ge=1, le=20000)
    defects: bool = True


class Step(BaseModel):
    rounds: int = Field(1, ge=1, le=200)


class Workers(BaseModel):
    n: int = Field(3, ge=1, le=6)


class Worker(BaseModel):
    worker: int = Field(0, ge=0, le=5)


class SqlIn(BaseModel):
    sql: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def state() -> dict:
    with _lock:
        return _p[0].state()


@app.get("/api/canned")
def canned() -> dict:
    return CANNED


@app.post("/api/reset")
def reset() -> dict:
    with _lock:
        _reset()
        return _p[0].state()


@app.post("/api/produce")
def produce(b: Produce) -> dict:
    with _lock:
        injected = _p[0].stream.produce(b.n, b.defects)
        return {"injected": injected, **_p[0].state()}


@app.post("/api/step")
def step(b: Step) -> dict:
    with _lock:
        n = _p[0].step(b.rounds)
        return {"read": n, **_p[0].state()}


@app.post("/api/workers")
def workers(b: Workers) -> dict:
    with _lock:
        _p[0].set_workers(b.n)
        return _p[0].state()


@app.post("/api/crash")
def crash(b: Worker) -> dict:
    with _lock:
        _p[0].crash(b.worker)
        return _p[0].state()


@app.post("/api/revive")
def revive(b: Worker) -> dict:
    with _lock:
        _p[0].revive(b.worker)
        return _p[0].state()


@app.post("/api/sql")
def sql(b: SqlIn) -> dict:
    with _lock:
        try:
            return run_select(_p[0].db, b.sql)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

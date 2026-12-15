from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .engine import ENGINE, FAULTS

app = FastAPI(title="third-chair-demo")
STATIC = Path(__file__).parent / "static"


class TickBody(BaseModel):
    n: int = 1


class FaultBody(BaseModel):
    fault: str


class RepairBody(BaseModel):
    source: str | None = None
    day: int | None = None


class ReplayBody(BaseModel):
    source: str | None = None


@app.get("/health")
def health():
    return {"status": "ok", "demo": "third-chair", "data": "synthetic", "db": "sqlite (in-memory, resettable)"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return ENGINE.state()


@app.get("/api/meta")
def meta():
    return {"faults": FAULTS, "tracks": len(ENGINE.tracks), "sources": list(ENGINE.src)}


@app.post("/api/tick")
def tick(b: TickBody):
    ENGINE.tick(max(1, min(b.n, 100)))
    return ENGINE.state()


@app.post("/api/run")
def run():
    ENGINE.run()
    return ENGINE.state()


@app.post("/api/reset")
def reset():
    ENGINE.reset()
    return ENGINE.state()


@app.post("/api/scenario")
def scenario():
    return {"armed": ENGINE.scenario()}


@app.post("/api/sources/{source}/break")
def break_source(source: str, b: FaultBody):
    try:
        return ENGINE.arm(source, b.fault)
    except KeyError:
        raise HTTPException(404, "unknown source or fault") from None


@app.get("/api/dlq")
def dlq():
    return {"rows": ENGINE.dlq()}


@app.post("/api/dlq/replay")
def replay(b: ReplayBody):
    return ENGINE.replay_dlq(b.source)


@app.get("/api/queue")
def queue(kind: str | None = None, unlicensed: bool = False, source: str | None = None, limit: int = 60):
    return ENGINE.queue(kind, unlicensed, source, min(limit, 200))


@app.get("/api/cases")
def cases():
    return {"rows": ENGINE.cases()}


@app.post("/api/cases/{case_id}/advance")
def advance(case_id: int):
    try:
        return ENGINE.advance(case_id)
    except KeyError:
        raise HTTPException(404, "no such case") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/recon")
def recon():
    return ENGINE.recon()


@app.post("/api/recon/repair")
def repair(b: RepairBody):
    ENGINE.repair(b.source, b.day)
    ENGINE.drain()
    return ENGINE.recon()


@app.get("/api/vendors")
def vendors():
    return ENGINE.vendors()

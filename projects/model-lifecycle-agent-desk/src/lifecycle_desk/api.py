from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from lifecycle_desk import __version__, engine, evaluate
from lifecycle_desk.data import BY_ID, PROD, REGIONS, RELEASES, SLO

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Model lifecycle agent desk", version=__version__)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "releases": len(RELEASES)}


@app.get("/api/releases")
def releases() -> dict:
    return {"releases": [{k: r[k] for k in ("id", "title", "kind", "stage", "blurb", "touches")} for r in RELEASES],
            "slo": SLO, "production": PROD, "regions": REGIONS}


class RunReq(BaseModel):
    release: str


@app.post("/api/run")
def run(req: RunReq) -> dict:
    if req.release not in BY_ID:
        raise HTTPException(404, f"unknown release {req.release!r}")
    return engine.run(req.release)


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.report()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

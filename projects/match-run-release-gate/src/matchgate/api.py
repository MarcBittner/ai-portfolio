from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import runs
from .service import Refused, Service

app = FastAPI(title="Match run release gate", version="0.1.0")
service = Service()
STATIC = Path(__file__).parent / "static"


class Decision(BaseModel):
    a: str = Field(max_length=16)
    b: str = Field(max_length=16)
    same: bool


def _known(run_id: str) -> str:
    if run_id != "published" and run_id not in runs.RUNS:
        raise HTTPException(404, "no such run")
    return run_id


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    return service.state()


@app.get("/api/runs/{run_id}")
def run(run_id: str) -> dict:
    return service.run_view(_known(run_id))


@app.get("/api/runs/{run_id}/sweep")
def sweep(run_id: str) -> list[dict]:
    return service.sweep(_known(run_id))


@app.post("/api/runs/{run_id}/publish")
def publish(run_id: str) -> dict:
    try:
        service.publish(_known(run_id))
    except Refused as why:
        raise HTTPException(409, str(why)) from None
    return service.state()


@app.post("/api/rollback")
def rollback() -> dict:
    try:
        service.rollback()
    except Refused as why:
        raise HTTPException(409, str(why)) from None
    return service.state()


@app.post("/api/decisions")
def decide(decision: Decision) -> dict:
    try:
        service.decide(decision.a, decision.b, decision.same)
    except KeyError:
        raise HTTPException(404, "no such pair") from None
    return service.state()


@app.post("/api/reset")
def reset() -> dict:
    service.reset()
    return service.state()


@app.get("/api/profiles")
def profiles(run: str = "published", q: str = "") -> list[dict]:
    return service.profiles(_known(run), q[:80])


@app.get("/api/profiles/{canonical_id}")
def profile(canonical_id: str, run: str = "published") -> dict:
    try:
        return service.profile(_known(run), canonical_id)
    except KeyError:
        raise HTTPException(404, "no such profile") from None

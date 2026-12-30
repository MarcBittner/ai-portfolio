from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import core

app = FastAPI(title="Database resize recovery drill")
STATIC = Path(__file__).parent / "static"


class Guards(BaseModel):
    retries: bool = True
    idempotency: bool = True
    fence: bool = True
    rollback: bool = True


class Run(BaseModel):
    fail_step: Literal["snapshot", "provision", "restore", "sync", "repoint", "retire"] | None = None
    failure: Literal["lost_reply", "worker_killed", "disk_full"] | None = None
    guards: Guards = Guards()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/options")
def options():
    return {"steps": core.STEPS, "failures": core.FAILURES, "safeguards": core.SAFEGUARDS}


@app.post("/api/run")
def run(body: Run):
    failure = body.failure if body.fail_step else None
    return core.run(body.fail_step, failure, body.guards.model_dump())


@app.post("/api/drill")
def drill(body: Guards):
    return core.drill(body.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

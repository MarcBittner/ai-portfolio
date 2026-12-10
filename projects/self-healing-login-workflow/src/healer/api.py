from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .bench import bench
from .runner import run
from .vendor import VERSIONS
from .workflow import WORKFLOW

app = FastAPI(title="self-healing-login-workflow")
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    version: str
    use_model: bool = True
    approve: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info() -> dict:
    return {"versions": VERSIONS, "workflow": [s.model_dump() for s in WORKFLOW]}


@app.post("/api/run")
def api_run(body: RunRequest, request: Request) -> dict:
    if body.version not in VERSIONS:
        raise HTTPException(404, "unknown page version")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return run(body.version, use_model=body.use_model, approve=body.approve, visitor=visitor)


@app.get("/api/bench")
def api_bench() -> dict:
    return bench()

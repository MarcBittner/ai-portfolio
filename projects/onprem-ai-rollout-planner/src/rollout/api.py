from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .core import SAMPLE, Discovery, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="On-prem AI rollout planner")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
    error = exc.errors()[0]
    field = ".".join(str(p) for p in error["loc"][1:]) or "body"
    return JSONResponse({"detail": f"{field}: {error['msg']}"}, status_code=422)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return SAMPLE


@app.post("/api/plan")
def make_plan(body: Discovery) -> dict:
    return plan(body)

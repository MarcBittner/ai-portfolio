from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import Study, compare, job_file, run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Headless sweep desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class SweepRequest(BaseModel):
    study: Study = Study()
    previous: list[Study] = Field([], max_length=5)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
    error = exc.errors()[0]
    field = ".".join(str(p) for p in error["loc"][1:] if p != "study") or "study"
    return JSONResponse({"detail": f"{field}: {error['msg'].removeprefix('Value error, ')}"}, status_code=422)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/sweep")
def sweep(body: SweepRequest) -> dict:
    return {**run(body.study, body.previous), "places": compare(body.study), "job_file": job_file(body.study)}

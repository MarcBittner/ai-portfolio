"""Stateless by design: the browser holds the files and sends them with each request."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import change, estate, fix, rehearse
from .net import InputError, start_clock

app = FastAPI(title="Default-deny cutover rehearsal")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = Path(__file__).parent / "sample"
ORDER = ["plan.yaml", "fw-campus.cfg", "fw-colo.cfg", "fw-acquired.cfg", "aws.json", "azure.json", "flows.csv"]
MAX_BODY = 2_500_000

Files = dict[str, str]


class Rehearsal(BaseModel):
    files: Files
    decisions: dict[str, str] = Field(default_factory=dict)


class Wave(Rehearsal):
    wave: int = Field(ge=1, le=10)


class Script(BaseModel):
    running: Files
    files: Files
    wave: int = Field(ge=1, le=10)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this demo takes: 2.5 MB for all files together."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"detail": f"Cannot use this input: {where}: {first['msg']}"}, 422)


@app.exception_handler(InputError)
async def unusable(_: Request, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(Exception)
async def fault(_: Request, __: Exception):
    return JSONResponse({"detail": "This could not be calculated. Undo your last change to the files and try again."}, 500)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"files": {n: (SAMPLE / n).read_text() for n in ORDER}}


@app.post("/api/rehearse")
def run(body: Rehearsal) -> dict:
    start_clock()
    return rehearse.rehearse(estate.load(body.files), body.decisions)


@app.post("/api/rules")
def rules(body: Wave) -> dict:
    start_clock()
    return fix.write_rules(body.files, body.wave, body.decisions)


@app.post("/api/script")
def script(body: Script) -> dict:
    start_clock()
    return change.script(body.running, body.files, body.wave)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

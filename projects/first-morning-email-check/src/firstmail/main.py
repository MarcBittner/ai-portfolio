"""Serves the page and checks the exports. Nothing is stored: the browser sends files and answers with each request."""
import os
import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from . import check, sample_files, stages
from .files import FileError

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BYTES = 2_000_000
SAMPLE_DAY = {False: date(2027, 3, 9), True: date(2027, 3, 10)}
# One check after the other: side by side they slow each other down and need more memory.
turn = threading.Lock()


class Exports(BaseModel):
    model_config = ConfigDict(extra="forbid")
    files: dict[str, str]
    today: date


class Check(Exports):
    answers: dict[str, str] = Field(default_factory=dict)


class Stage(Exports):
    stage: str = Field(max_length=200)


app = FastAPI(title="First morning email check")


@app.exception_handler(FileError)
async def bad_file(_: Request, error: FileError):
    return JSONResponse({"error": str(error)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, __: RequestValidationError):
    return JSONResponse({"error": "The request was not understood. Check the date and load the files again."}, 422)


@app.exception_handler(HTTPException)
async def lost(request: Request, error: HTTPException):
    path = request.url.path
    if error.status_code == 404 and request.method == "GET" and path != "/" and not path.startswith(("/api", "/assets")):
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, error.status_code, error.headers)


@app.exception_handler(Exception)
async def fault(_: Request, __: Exception):
    return JSONResponse({"error": "These files could not be checked. Your answers are kept; undo the last change and try again."}, 500)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BYTES:
            return JSONResponse({"error": "The files are larger than 2 MB together. This demo takes smaller ones."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    elif not request.url.path.startswith("/assets"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample(later: bool = False):
    return {"files": sample_files(later=later), "today": SAMPLE_DAY[later]}


@app.post("/api/check")
def run_check(ask: Check):
    with turn:
        return check.run(check.load(ask.files), ask.answers, ask.today, strict=False)


@app.post("/api/stage")
def explain_stage(ask: Stage):
    with turn:
        data = check.load(ask.files)
        result = check.run(data, {}, ask.today)
    return stages.ask(result, ask.stage, sorted({d["stage"] for d in data["deals"]}))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

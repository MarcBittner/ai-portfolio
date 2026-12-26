import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, note, prove, samples
from .logs import OutOfTime

app = FastAPI(title="Security exercise proof bench")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 700_000


class Draft(BaseModel):
    exercise: prove.Exercise
    changes: list[str] = Field(default=[], max_length=40)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "This exercise is too large. Shorten the logs."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def say_it_plainly(request: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x not in ("body", "exercise"))
    return JSONResponse({"detail": f"{where or 'Request'}: {first['msg'].removeprefix('Value error, ')}"}, 422)


@app.exception_handler(prove.Busy)
def say_it_is_busy(request: Request, e: prove.Busy) -> JSONResponse:
    return JSONResponse({"detail": "Many exercises are being checked right now. Try again in a minute."}, 503)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def sample_chapter() -> dict:
    return samples.load()


@app.post("/api/prove")
def run_checks(d: Draft) -> dict:
    try:
        report = prove.prove(d.exercise)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return report | {"note": note.write(d.exercise, report, d.changes)}


@app.post("/api/suggest")
def more_answers(d: Draft) -> dict:
    try:
        return ai.suggest(d.exercise)
    except (ValueError, OutOfTime) as e:
        raise HTTPException(422, str(e) or "The checks took too long. Shorten the logs or the query.") from None


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

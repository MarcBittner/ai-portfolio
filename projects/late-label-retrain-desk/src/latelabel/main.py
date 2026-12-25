import asyncio
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import files, sample
from .monitor import Settings, review
from .train import compare, replay

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 6_000_000
LARGE = 200_000  # a request of this size carries a file; several full files at once do not fit in 256 MB
MAX_WAITING = 8
LABELS = {"weeks": "Weeks under review", "tolerance": "Error you accept", "window": "An outcome can take",
          "check_cost": "Cost to check", "miss_cost": "Cost of one missed case", "as_of": "Today is"}
DATES = {"as_of", "window_start", "window_end", "until", "start", "end", "final_on"}

app = FastAPI(title="Late-label retrain desk", docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    model: str | None = None
    csv: str | None = None
    as_of: date | None = None
    window_end: date | None = None
    weeks: int = Field(8, ge=1, le=26)
    tolerance: float = Field(0.25, ge=0.05, le=2)
    window: int = Field(90, ge=2, le=365)
    check_cost: float = Field(10, gt=0, le=1e6)
    miss_cost: float = Field(100, gt=0, le=1e7)


one_file = asyncio.Semaphore(1)
waiting = 0


async def in_turn(request, call_next):
    """Large files are received side by side but read and computed one after the other."""
    global waiting
    if waiting >= MAX_WAITING:
        return JSONResponse({"detail": "Other files are being checked right now. Press the button again in a "
                                       "minute."}, 503)
    waiting += 1
    try:
        await request.body()
        async with one_file:
            return await call_next(request)
    finally:
        waiting -= 1


@app.middleware("http")
async def headers(request: Request, call_next):
    too_large = JSONResponse({"detail": "The file is larger than 6 MB. Send a shorter period."}, 413)
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return too_large
    if "transfer-encoding" in request.headers:  # no length was announced, so count while it arrives
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY:
                return too_large
        request._body = bytes(body)  # where Starlette keeps a body that was read here, for the handler
        size = len(body)
    else:
        size = int(request.headers.get("content-length") or 0)
    response = await (in_turn(request, call_next) if size > LARGE else call_next(request))
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(_, error):
    first = error.errors()[0]
    name = LABELS.get(first["loc"][-1], first["loc"][-1])
    return JSONResponse({"detail": f"{name}: {first['msg'].replace('Input', 'the value')}."}, 422)


@app.exception_handler(ValueError)
async def refused(_, error):
    return JSONResponse({"detail": str(error)}, 422)


def dated(value):
    if isinstance(value, dict):
        return {k: date.fromordinal(v).isoformat() if k in DATES and v is not None else dated(v)
                for k, v in value.items()}
    return [dated(v) for v in value] if isinstance(value, list) else value


def read(ask):
    if ask.csv is not None:
        log, notes = files.parse(ask.csv, ask.window)
        today = ask.as_of.toordinal() if ask.as_of else log.finished_through
    elif ask.model in sample.BY_ID:
        log, notes = sample.load(ask.model), []
        today = ask.as_of.toordinal() if ask.as_of else sample.TODAY
    else:
        raise ValueError("Choose one of the sample models or send a file.")
    end = min(ask.window_end.toordinal(), today) if ask.window_end else today
    window = sample.BY_ID[ask.model].window if ask.csv is None else ask.window
    return log, notes, Settings(today, end, ask.weeks, ask.tolerance, window)


@lru_cache(maxsize=64)
def sample_review(model, settings):
    return review(sample.load(model), settings)


@lru_cache(maxsize=64)
def sample_compare(model, settings):
    return compare(sample.load(model), settings)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/models")
def models():
    out = []
    for m in sample.MODELS:
        r = sample_review(m.id, Settings(sample.TODAY, sample.TODAY, 8, 0.25, m.window))
        out.append({"id": m.id, "name": m.name, "team": m.team, "cases": m.cases, "outcomes": m.outcomes,
                    "window": m.window, "segment_by": m.segment_by, "check": m.check, "check_cost": m.check_cost,
                    "miss_cost": m.miss_cost, "plain": r["plain"], "corrected": r["overall"]["ratio"],
                    "verdict": r["verdict"]})
    return {"today": (date.fromordinal(sample.TODAY)).isoformat(), "models": dated(out)}


@app.post("/api/review")
def api_review(ask: Ask):
    log, notes, s = read(ask)
    r = review(log, s) if ask.csv is not None else sample_review(ask.model, s)
    return dated({**r, "notes": notes, "features": log.features, "tolerance": s.tolerance, "filing_window": s.window})


@app.post("/api/compare")
def api_compare(ask: Ask):
    log, _, s = read(ask)
    return dated(compare(log, s) if ask.csv is not None else sample_compare(ask.model, s))


@app.post("/api/replay")
def api_replay(ask: Ask):
    if ask.check_cost >= ask.miss_cost:
        raise ValueError("A check must cost less than a missed case, or checking never pays.")
    log, _, s = read(ask)
    return dated(replay(log, s, ask.check_cost, ask.miss_cost))


@app.get("/api/sample-file/{model}")
def sample_file(model: str):
    if model not in sample.BY_ID:
        return JSONResponse({"detail": "There is no sample with that name."}, 404)
    return Response(sample.as_csv(model), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{model}.csv"'})


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

"""HTTP API. Each request carries the whole week, so visitors never meet and a restart loses nothing."""
import os
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import sample
from .model import Week
from .plan import SearchFailed
from .rescue import Event, NotPossible, Step, answer
from .tables import BadTable, read_week

MAX_BODY = 200_000
app = FastAPI(title="Infra week rescue desk", redoc_url=None)
BUSY = threading.Semaphore(2)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and not length.isdigit():
        return JSONResponse({"error": "The request must state its length."}, 411)
    if request.method == "POST" and int(length) > MAX_BODY:
        return JSONResponse({"error": "That is too large. At most 200 KB fit."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x != "body")
    return JSONResponse({"error": f"{where or 'Request'}: {first['msg']}"}, 422)


@app.exception_handler(HTTPException)
async def refused(_: Request, e: HTTPException):
    return JSONResponse({"error": e.detail}, e.status_code)


class PlanIn(BaseModel):
    week: Week | None = None  # none: the sample team
    events: list[Event] = Field(default=[], max_length=12)
    steps: list[Step] = Field(default=[], max_length=8)
    reserve: int | None = Field(None, ge=0, le=60)
    notice: int = Field(2, ge=0, le=5)


class TablesIn(BaseModel):
    jobs: str = Field(max_length=40_000)
    people: str = Field(max_length=20_000)
    windows: str = Field(max_length=10_000)


def _solve(q: PlanIn) -> dict:
    with BUSY:
        return answer(q.week or sample.sample(), q.events, q.steps, q.reserve, q.notice)


@lru_cache(128)
def _answer(body: str) -> dict:
    """Only for the sample team: a visitor's own week is never kept."""
    return _solve(PlanIn.model_validate_json(body))


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return {"jobs": sample.JOBS, "people": sample.PEOPLE, "windows": sample.WINDOWS, "events": sample.EVENTS,
            "week": sample.sample().model_dump()}


@app.post("/api/tables")
def post_tables(t: TablesIn):
    try:
        return read_week(t.jobs, t.people, t.windows).model_dump()
    except BadTable as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/plan")
def post_plan(q: PlanIn):
    try:
        return _solve(q) if q.week else _answer(q.model_dump_json())
    except NotPossible as e:
        raise HTTPException(409, str(e)) from e
    except SearchFailed as e:
        raise HTTPException(422, "This week is too large to plan in the time this demo allows. Try fewer jobs.") from e


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))

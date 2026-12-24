import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .compare import CompareError, compare
from .log import MAX_LINES, parse_log
from .repair import RepairError, apply_actions
from .sample import sample_log
from .trace import trace

MAX_LOG = 1_500_000
MAX_BODY = 4_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Stale listing tracer")

HomeId = Annotated[str, Field(min_length=1, max_length=64)]


class HomeAction(BaseModel):
    type: Literal["evict", "reindex", "refetch"]
    home: HomeId


class Redeliver(BaseModel):
    type: Literal["redeliver"]
    home: HomeId
    guard: bool = False


class Repair(BaseModel):
    type: Literal["repair"]
    homes: list[HomeId] = Field(min_length=1, max_length=200)


class Investigate(BaseModel):
    log: str | None = Field(default=None, max_length=MAX_LOG)
    target_s: int = Field(default=300, ge=1, le=86400)
    actions: list[Annotated[HomeAction | Redeliver | Repair, Field(discriminator="type")]] = Field(
        default_factory=list, max_length=100)


class Days(BaseModel):
    version_check: float = Field(default=2, ge=0, le=100, allow_inf_nan=False)
    retry: float = Field(default=1, ge=0, le=100, allow_inf_nan=False)
    fill_check: float = Field(default=2, ge=0, le=100, allow_inf_nan=False)
    short_ttl: float = Field(default=0.5, ge=0, le=100, allow_inf_nan=False)
    sweep: float = Field(default=4, ge=0, le=100, allow_inf_nan=False)


class Compare(BaseModel):
    log: str | None = Field(default=None, max_length=MAX_LOG)
    target_s: int = Field(default=300, ge=1, le=86400)
    read_limit: float = Field(default=8, ge=1, le=1000, allow_inf_nan=False)
    sweep_min: int = Field(default=5, ge=1, le=60)
    days: Days = Field(default_factory=Days)


@app.middleware("http")
async def refuse_large_bodies(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "content-length" not in request.headers):
        return JSONResponse({"detail": "The log is too large. Send at most 1.5 MB."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError) -> JSONResponse:
    """One plain sentence, without the input that caused it."""
    first = e.errors()[0]
    field = " ".join(str(x) for x in first["loc"][1:])
    known = {("log", "string_too_long"): "The log is too large. Send at most 1.5 MB.",
             ("actions", "too_long"): "A log takes at most 100 repairs. Undo the last one."}
    return JSONResponse({"detail": known.get((field, first["type"]), f"{field or 'request'}: {first['msg']}")}, 422)


def read(log: str | None):
    lines, problems = parse_log(sample_log() if log is None else log)
    if not lines:
        first = f" Line {problems[0]['line']}: {problems[0]['reason']}." if problems else ""
        raise HTTPException(422, f"No line of this log can be used.{first}")
    if len(lines) > MAX_LINES:
        raise HTTPException(422, f"The log has {len(lines)} usable lines. The limit is {MAX_LINES}.")
    return lines, problems


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample", response_class=PlainTextResponse)
def sample() -> str:
    return sample_log()


@app.post("/api/investigate")
def investigate(body: Investigate) -> dict:
    lines, problems = read(body.log)
    first_new = max(x.no for x in lines)
    try:
        after, results = apply_actions(lines, [a.model_dump() for a in body.actions])
    except RepairError as e:
        raise HTTPException(409, str(e)) from e
    return {**trace(after, body.target_s), "problems": problems[:20], "problem_count": len(problems),
            "log": {x.no: x.dump() for x in after}, "log_lines": len(lines), "repaired_from": first_new + 1,
            "results": results}


@lru_cache(maxsize=64)
def compare_sample(target_s: int, read_limit: float, sweep_min: int, days: tuple) -> dict:
    return compare(read(None)[0], target_s, read_limit, sweep_min, dict(days))


@app.post("/api/compare")
def compare_changes(body: Compare) -> dict:
    days = body.days.model_dump()
    if body.log is None:
        return compare_sample(body.target_s, body.read_limit, body.sweep_min, tuple(days.items()))
    try:
        return compare(read(body.log)[0], body.target_s, body.read_limit, body.sweep_min, days)
    except CompareError as e:
        raise HTTPException(422, str(e)) from e


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))

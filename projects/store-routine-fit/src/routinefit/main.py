from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import desk
from .model import (
    Assumptions,
    CsvProblem,
    Routine,
    Scenario,
    Store,
    Strict,
    stores_from_csv,
    stores_to_csv,
)
from .rules import Bad
from .sample import sample

MAX_BODY = 200_000

app = FastAPI(title="Store routine fit")
answers = desk.Answers()


class StoreIn(Strict):
    store: Store
    routine: Routine
    assumptions: Assumptions = Assumptions()


class PlanIn(StoreIn):
    option: str = Field(default="as_is", max_length=24)
    day: Literal["truck", "plain", "weekend"]
    bad: Literal["none", "call_out", "truck_late"] = "none"
    person: str = Field(default="", max_length=40)


class ReleaseIn(Strict):
    scenario: Scenario
    picks: dict[str, str] = Field(max_length=12)


def _problem(status: int, problems: list[str], **more) -> JSONResponse:
    return JSONResponse({"problems": problems, **more}, status_code=status)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return _problem(411, ["The request must say how long it is."])
        if int(size) > MAX_BODY:
            return _problem(413, ["That is too large. Twelve stores need far less."])
    return await call_next(request)


def _where(loc: tuple, body: object) -> str:
    """'Harbor Mall, handhelds' instead of 'stores 1 handhelds'."""
    words, at = [], body
    for part in loc[1:]:
        at = at[part] if isinstance(at, dict) and part in at else (
            at[part] if isinstance(at, list) and isinstance(part, int) and part < len(at) else None
        )  # fmt: skip
        if isinstance(part, int) and isinstance(at, dict) and at.get("name"):
            words[-1:] = [str(at["name"])[:60]]
        elif part != "scenario":
            words.append(str(part).replace("_", " "))
    return ", ".join(words)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    out = []
    for err in e.errors()[:6]:
        where = _where(err["loc"], e.body)
        out.append(f"{where}: {err['msg'].removeprefix('Value error, ')}".removeprefix(": "))
    return _problem(422, out)


@app.exception_handler(CsvProblem)
async def bad_csv(_: Request, e: CsvProblem) -> JSONResponse:
    return _problem(422, e.problems)


@app.exception_handler(desk.Unknown)
async def unknown(_: Request, e: desk.Unknown) -> JSONResponse:
    return _problem(422, [str(e)])


@app.exception_handler(desk.Refused)
async def refused(_: Request, e: desk.Refused) -> JSONResponse:
    lines = [f"{r['store']}, {r['option']}: {r['reason']}" for r in e.stores]
    return _problem(409, lines, refused=e.stores)


@app.exception_handler(desk.Busy)
async def busy(_: Request, e: desk.Busy) -> JSONResponse:
    return _problem(429, ["Other visitors are calculating. Try again in a few seconds."])


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
async def get_sample() -> Scenario:
    return sample()


@app.post("/api/check")
async def check(body: Scenario) -> dict:
    """Is the input usable? Asked before a form replaces what is on screen."""
    return {"stores": len(body.stores)}


@app.post("/api/store")
def post_store(body: StoreIn) -> dict:
    return desk.store_view(answers.get(body.store, body.routine, body.assumptions))


@app.post("/api/advice")
def post_advice(body: Scenario) -> dict:
    return desk.advice(body, answers)


@app.post("/api/plan")
def post_plan(body: PlanIn) -> dict:
    option = desk.find(answers.get(body.store, body.routine, body.assumptions), body.option)
    with answers.working():
        return desk.day_plan(option, body.day, Bad(body.bad, body.person), body.assumptions)


@app.post("/api/release")
def post_release(body: ReleaseIn) -> dict:
    return desk.release(body.scenario, body.picks, answers)


@app.post("/api/stores/import")
async def import_stores(request: Request) -> list[Store]:
    try:
        text = (await request.body()).decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvProblem(["The file is not plain text. Save it as CSV (UTF-8)."]) from None
    return await run_in_threadpool(stores_from_csv, text)


@app.post("/api/stores/export")
def export_stores(body: list[Store]) -> PlainTextResponse:
    return PlainTextResponse(stores_to_csv(body[:12]), media_type="text/csv")


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")

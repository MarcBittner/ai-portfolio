"""The HTTP side. Nothing is kept: each request carries its roadmap and the changes made to it."""
import asyncio
import json
import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException

from . import note, tables
from .changes import Refused
from .plan import Plan
from .sample import sample_plan
from .view import advice_view, look, replay

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist" / "browser"))
BIGGEST = 400_000
WAIT = 25
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "frame-ancestors 'self'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}

app = FastAPI(title="Prototype to fab roadmap", docs_url=None, redoc_url=None, openapi_url=None)
_worker = asyncio.Semaphore(1)  # the advice is the only slow answer; those who wait for it hold no thread
_answers: OrderedDict[str, dict] = OrderedDict()
KEPT = 64
WRONG = {
    "freezes": tables.FREEZES,
    "late_share": "The cost of one release late must be from 0 to 100 % of a miss.",
    "roadmap": "The roadmap table is too long for this demo.",
    "team": "The team table is too long for this demo.",
    "history": "The table of finished work is too long for this demo.",
    "changes": "This demo takes 100 changes at most. Undo one, or start again."}
LOST = """<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Not found</title>
<body style="font-family:sans-serif;padding:24px"><p>There is no page at this address.</p>
<p><a href="/">Open the roadmap</a></p></body></html>"""


class Ask(BaseModel):
    plan: dict[str, Any] | None = None
    changes: list[dict[str, Any]] = Field(default=[], max_length=100)
    most: int = Field(3, ge=1, le=5)


class Import(BaseModel):
    roadmap: str = Field(max_length=150_000)
    team: str = Field(max_length=20_000)
    history: str = Field(max_length=150_000)
    freezes: list[int] = Field(min_length=2, max_length=2)
    late_share: float = Field(0.5, ge=0, le=1)


class Busy(Exception):
    pass


@asynccontextmanager
async def worker():
    try:
        await asyncio.wait_for(_worker.acquire(), WAIT)
    except TimeoutError:
        raise Busy from None
    try:
        yield
    finally:
        _worker.release()


def _said(status: int, text: str) -> JSONResponse:
    return JSONResponse({"error": text}, status_code=status)


@app.exception_handler(Refused)
@app.exception_handler(tables.BadTable)
async def _refused(_: Request, e: Exception):
    return _said(422, str(e))


@app.exception_handler(ValidationError)
async def _bad_plan(_: Request, e: ValidationError):
    return _said(422, tables.in_words(e))


@app.exception_handler(RequestValidationError)
async def _bad_request(_: Request, e: RequestValidationError):
    return _said(422, next((WRONG[p] for p in e.errors()[0]["loc"] if p in WRONG), "This request cannot be read."))


@app.exception_handler(HTTPException)
async def _no_answer(request: Request, e: HTTPException):
    if e.status_code != 404:
        return _said(e.status_code, "This request cannot be read.")
    if request.url.path.startswith("/api/"):
        return _said(404, "There is nothing at this address.")
    return HTMLResponse(LOST, 404)


@app.exception_handler(Busy)
async def _busy(_: Request, __: Busy):
    return _said(429, "Many people are using this page right now. Please press again in a moment.")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return _said(411, "The request has to say how long it is.")
        if int(size) > BIGGEST:
            return _said(413, "These tables are too large for the demo.")
    response = await call_next(request)
    response.headers.update(HEADERS)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache"  # an old page would ask for scripts that are gone
    return response


def _plan(ask: Ask) -> Plan:
    return Plan.model_validate(ask.plan) if ask.plan is not None else sample_plan()


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"plan": sample_plan().model_dump()}


@app.post("/api/look")
def look_at(ask: Ask):
    plan = _plan(ask)
    return look(plan, ask.changes)


@app.post("/api/advice")
async def advice(ask: Ask):
    plan = _plan(ask)
    key = json.dumps({"plan": plan.model_dump(), "changes": ask.changes, "most": ask.most})
    if key not in _answers:
        async with worker():
            if key not in _answers:  # the same question may have been answered while this one waited
                answer = await run_in_threadpool(advice_view, plan, ask.changes, ask.most)
                _answers[key] = answer
                if len(_answers) > KEPT:
                    _answers.popitem(last=False)
                return answer
    return _answers[key]


@app.post("/api/note")
def monday_note(ask: Ask):
    return note.write(look(_plan(ask), ask.changes))


@app.post("/api/import")
def read_tables(given: Import):
    plan = tables.read(given.roadmap, given.team, given.history, given.freezes)
    plan.late_share = given.late_share
    return {"plan": plan.model_dump()}


@app.post("/api/export")
def write_tables(ask: Ask):
    return tables.write(replay(_plan(ask), ask.changes)[0])


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

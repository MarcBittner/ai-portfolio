"""The HTTP side. Nothing is kept: each request carries its roadmap and the changes made to it."""
import json
import os
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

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
_workers = BoundedSemaphore(2)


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


@contextmanager
def worker():
    if not _workers.acquire(timeout=WAIT):
        raise Busy
    try:
        yield
    finally:
        _workers.release()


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
    first = e.errors()[0]
    field = " ".join(str(p) for p in first["loc"] if p != "body")
    return _said(422, f"This request cannot be read: {field} {first['msg'].lower()}.".replace(":  ", ": "))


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
    return response


@lru_cache(maxsize=64)
def _advice(key: str) -> dict:
    ask = json.loads(key)
    return advice_view(Plan.model_validate(ask["plan"]), ask["changes"], ask["most"])


def _plan(ask: Ask) -> Plan:
    return Plan.model_validate(ask.plan) if ask.plan is not None else sample_plan()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"plan": sample_plan().model_dump()}


@app.post("/api/look")
def look_at(ask: Ask):
    plan = _plan(ask)
    with worker():
        return look(plan, ask.changes)


@app.post("/api/advice")
def advice(ask: Ask):
    plan = _plan(ask)
    with worker():
        return _advice(json.dumps({"plan": plan.model_dump(), "changes": ask.changes, "most": ask.most}))


@app.post("/api/note")
def monday_note(ask: Ask):
    plan = _plan(ask)
    with worker():
        seen = look(plan, ask.changes)
    return note.write(seen)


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

from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from dataclasses import asdict
from functools import cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from .models import Hub, Portfolio, Skill, Strict
from .planner import NoPlan, Plan, changes, even_share, hire, plan
from .reader import read
from .sample import sample
from .table import BadTable, from_csv, plain_error, to_csv

MAX_BODY = 400_000
WAIT_SECONDS = 25

app = FastAPI(title="Labs to scale gate desk", docs_url=None, redoc_url=None, openapi_url=None)
_turn = threading.BoundedSemaphore(2)
_hire_turn = threading.BoundedSemaphore(1)


class Update(Strict):
    text: str = Field(min_length=1, max_length=4000)


class NextHire(Strict):
    portfolio: Portfolio
    without_k: float = Field(allow_inf_nan=False)  # what the plan on the page brings today
    hub: Hub
    skill: Skill


class Table(Strict):
    csv: str = Field(max_length=200_000)
    portfolio: Portfolio


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request has no length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "Too large. A portfolio may have 20 bets and 400 KB."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x + 1 if isinstance(x, int) else x) for x in first["loc"][1:])
    msg = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {msg}" if where else msg}, 422)


@contextmanager
def turn(line: threading.BoundedSemaphore):
    """A crowd waits instead of slowing everybody down, and plans never wait for hires."""
    if not line.acquire(timeout=WAIT_SECONDS):
        raise HTTPException(429, "Many plans are being computed right now. Try again in a minute.")
    try:
        yield
    finally:
        line.release()


def _answer(f: Portfolio) -> dict:
    after = _sample_plan() if _is_sample(f) else plan(f)
    out = asdict(after) | {"even": asdict(even_share(f)), "without_calls": None}
    if any(b.call != "auto" for b in f.bets):
        before = _plan_without_calls(f)
        old = {r.id: r for r in before.rows}
        moved = [
            {"id": r.id, "before": _place(old[r.id]), "after": _place(r)}
            for r in after.rows if r.id in set(changes(before, after))
        ]
        out["without_calls"] = {"value_k": before.value_k, "moved": moved}
    for s in out["services"]:
        del s["load"]
    return out


def _is_sample(f: Portfolio) -> bool:
    known = sample()
    return f.model_copy(update={"hire_month": known.hire_month}) == known


@cache
def _sample_plan() -> Plan:
    return plan(sample())


def _plan_without_calls(f: Portfolio) -> Plan:
    free = f.model_copy(update={"bets": [b.model_copy(update={"call": "auto"}) for b in f.bets]})
    return _sample_plan() if _is_sample(free) else plan(free)


def _place(r) -> dict:
    return {"state": r.state, "hub": r.hub, "start": r.start, "build_from": r.build_from, "live": r.live, "value_k": r.value_k}


@cache
def _known_hire(month: int, hub: Hub, skill: Skill):
    f = sample().model_copy(update={"hire_month": month})
    return hire(f, _sample_plan().value_k, hub, skill)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/plan")
def post_plan(f: Portfolio):
    with turn(_turn):
        try:
            return _answer(f)
        except NoPlan as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/hire")
def post_hire(n: NextHire):
    with turn(_hire_turn):
        try:
            if _is_sample(n.portfolio):
                return _known_hire(n.portfolio.hire_month, n.hub, n.skill)
            return hire(n.portfolio, n.without_k, n.hub, n.skill)
        except NoPlan as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/read")
def post_read(u: Update):
    return asdict(read(u.text))


@app.post("/api/import")
def post_import(t: Table):
    try:
        return from_csv(t.csv, t.portfolio)
    except BadTable as e:
        raise HTTPException(422, str(e)) from e
    except ValidationError as e:
        raise HTTPException(422, plain_error(e)) from e


@app.post("/api/export")
def post_export(f: Portfolio):
    return {"csv": to_csv(f)}


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")

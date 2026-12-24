from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .model import InputError, World, clock
from .plan import decision_days, double_everything, freeze, holds_up_to, make_plan
from .read import FILES, MAX_BYTES, read
from .render import diff, write
from .simulate import simulate, window
from .words import brief, moment, plan_rows, service_row, verdict

SAMPLE = {n: (Path(__file__).parent / "sample" / n).read_text() for n in FILES}


@asynccontextmanager
async def lifespan(_: FastAPI):
    # The first visitor also wakes the container, so the sample is worked out while the page loads.
    threading.Thread(target=warm, daemon=True).start()
    yield


app = FastAPI(title="Kickoff surge readiness plan", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2000)
turn = threading.Semaphore(1)  # one plan at a time keeps a small machine answering
checking = threading.Lock()  # two visitors with the same question share one answer


class Check(BaseModel):
    files: dict[str, str]
    turnout: int = Field(100, ge=50, le=200)


class PlanRequest(Check):
    day: int = Field(0, ge=0, le=4)
    refused: list[str] = Field(default_factory=list, max_length=50)


@app.exception_handler(InputError)
async def bad_input(_: Request, e: InputError) -> JSONResponse:
    return JSONResponse({"file": e.file, "line": e.line, "message": e.message}, status_code=422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BYTES * 8 or
                                     "content-length" not in request.headers):
        return JSONResponse({"file": None, "line": None, "message": "the files are too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"files": SAMPLE}


def scenario(world: World, turnout: float) -> dict:
    night = simulate(world, turnout)
    rows = [service_row(world, night, s, turnout) for s in sorted(world.services, key=lambda s: -s.priority)]
    games = sum(w.games for w in world.waves)
    return {"verdict": verdict(world, rows), "services": rows, "cost": round(night.cost, 2),
            "cost_per_game": round(night.cost / games, 4), "peak_nodes": night.peak_nodes,
            "holds_to": holds_up_to(world)}


def key(files: dict[str, str]) -> tuple[str, ...]:
    return tuple(files.get(n, "") for n in FILES)


# Results live only in memory, for the few most recent questions, so that flipping back is instant.
@lru_cache(maxsize=8)
def _checked(texts: tuple[str, ...], turnout: int) -> dict:
    world = read(dict(zip(FILES, texts)))
    start, _ = window(world.waves)
    return {
        "days": [moment(d) for d in decision_days(world)], "freeze": moment(freeze(world)), "start": start,
        "time_zone": world.policy.time_zone,
        "waves": [{"at": w.at, "time": clock(w.at), "label": w.label, "games": w.games} for w in world.waves],
        "current": scenario(world, turnout / 100), "double": scenario(double_everything(world), turnout / 100)}


def checked(texts: tuple[str, ...], turnout: int) -> dict:
    with checking:
        return _checked(texts, turnout)


@lru_cache(maxsize=8)
def planned(texts: tuple[str, ...], turnout: int, day: int, refused: frozenset[str]) -> dict:
    files = dict(zip(FILES, texts))
    world = read(files)
    plan = make_plan(world, turnout / 100, day, set(refused))
    new_files = write(files, world, plan.world)
    after = scenario(plan.world, turnout / 100)
    changes, closed = plan_rows(world, plan, day)
    return {"scenario": after, "changes": changes, "closed": closed, "files": new_files, "diff": diff(files, new_files),
            "brief": brief(world, plan.world, checked(texts, turnout)["current"], after, changes, closed,
                           turnout)}


def warm() -> None:
    checked(key(SAMPLE), 100)
    with turn:
        planned(key(SAMPLE), 100, 0, frozenset())


@app.post("/api/check")
def check(q: Check) -> dict:
    return checked(key(q.files), q.turnout)


@app.post("/api/plan")
def plan(q: PlanRequest):
    if not turn.acquire(timeout=25):
        return JSONResponse({"file": None, "line": None, "message": "Several plans are being worked out. Try again."},
                            status_code=429)
    try:
        return planned(key(q.files), q.turnout, q.day, frozenset(q.refused))
    finally:
        turn.release()


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))

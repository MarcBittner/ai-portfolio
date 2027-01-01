"""The web page and its two calls. Nothing is stored, so visitors cannot see each other's changes."""

import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from . import evenings, run, sim

WEB = Path(__file__).parent / "web"
# Each press holds about a thousand pictures; two at a time keeps memory small.
_presses = threading.BoundedSemaphore(2)


@lru_cache(maxsize=1)
def first_view() -> dict:
    e = sim.Evening.prepared()
    k = run.known()
    band = [(t, *k["forecast"].band(t)) for t in range(int(e.now), int(e.half_time) + 1, 30)]
    return {
        "loss": e.loss,
        "now": e.now,
        "end": e.half_time,
        "limit_ms": k["limit_ms"],
        "readings": k["readings"],
        "band": band,
        "early": k["early"],
        "late": k["late"],
        "early_clock": run.clock(k["early"]),
        "late_clock": run.clock(k["late"]),
        "last_safe": run.clock(k["last_safe"]),
        "last_safe_s": k["last_safe"],
        "default": "break",
        "choices": [
            {"id": "now", "label": "Now", "detail": "during play", "t": run.moment(e, "now"),
             "clock": run.clock(e.now)},
            {"id": "break", "label": "Next break", "detail": "play has stopped", "t": e.next_break,
             "clock": run.clock(e.next_break)},
            {"id": "halftime", "label": "Half time", "detail": "the long pause", "t": e.half_time,
             "clock": run.clock(e.half_time)},
        ],
        "picture": run.first_picture(),
        "count": evenings.load(),
    }


@asynccontextmanager
async def lifespan(_: FastAPI):
    first_view()
    yield


app = FastAPI(title="Drifting clock switch timer", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2000)


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    when: Literal["now", "break", "halftime"]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/evening")
def evening() -> dict:
    return first_view()


@app.post("/api/switch")
def switch(body: Switch) -> dict:
    with _presses:
        return run.press(body.when)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

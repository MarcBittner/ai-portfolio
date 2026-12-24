"""HTTP face of the desk. It keeps nothing: every request carries the whole window and gets the whole answer."""

import os
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, model_validator

from . import planner, sample
from .artefacts import Unreadable

MAX_BODY = 1_000_000
Short = Annotated[str, StringConstraints(max_length=80)]
Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,30}$")]
Body = Annotated[str, StringConstraints(max_length=200_000)]


class Window(BaseModel):
    start: Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
    minutes: int = Field(ge=10, le=720)
    engineers: int = Field(ge=1, le=6)
    keep_way_back: bool


class Cluster(BaseModel):
    name: Short
    cloud: Literal["Azure", "AWS"]
    version: Short
    live: Body


class Artefact(BaseModel):
    name: Short
    text: Body


class Change(BaseModel):
    id: Id
    title: Short = ""
    team: Short = ""
    pipeline: Short = ""
    run: Short = ""
    cluster: Short
    priority: Literal["must", "should", "could"]
    minutes: int = Field(ge=1, le=720)
    undo_minutes: int = Field(ge=0, le=720)
    state: Short = ""
    artefacts: list[Artefact] = Field(max_length=5)


class Space(BaseModel):
    window: Window
    clusters: list[Cluster] = Field(min_length=1, max_length=5)
    changes: list[Change] = Field(max_length=10)

    @model_validator(mode="after")
    def names_are_unique(self):
        for what, names in (("change", [c.id for c in self.changes]), ("cluster", [c.name for c in self.clusters])):
            twice = {n for n in names if names.count(n) > 1}
            if twice:
                raise ValueError(f"Two {what}s are called {min(twice)}.")
        return self


class Assess(BaseModel):
    space: Space
    applied: list[Id] = []
    out: list[Id] = []
    clock: int = Field(0, ge=0, le=5000)

    @model_validator(mode="after")
    def ids_are_known(self):
        known = {c.id for c in self.space.changes}
        unknown = {*self.applied, *self.out, *([self.failed] if hasattr(self, "failed") else [])} - known
        if unknown:
            raise ValueError(f"There is no change {min(unknown)} in this window.")
        return self


class Recover(Assess):
    failed: Id


app = FastAPI(title="Shared release window desk")
one_at_a_time = threading.Lock()  # a search is pure CPU, so running two at once only makes both slower


@app.middleware("http")
async def refuse_large_bodies(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"error": "Send at most 1 MB."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p not in ("body", "space"))
    text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"error": f"{where}: {text}" if where else text}, 422)


@app.exception_handler(Unreadable)
async def unreadable(_: Request, error: Unreadable):
    return JSONResponse({"error": str(error)}, 422)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample.load()


@app.post("/api/assess")
def post_assess(body: Assess):
    with one_at_a_time:
        return planner.assess(body.space.model_dump(), body.applied, body.clock, body.out)


@app.post("/api/recover")
def post_recover(body: Recover):
    with one_at_a_time:
        return planner.recover(body.space.model_dump(), body.applied, body.failed, body.clock)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    async def page():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})

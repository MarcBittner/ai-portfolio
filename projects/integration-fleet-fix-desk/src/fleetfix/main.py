"""HTTP shell around the desk. Each request carries the visitor's own log of releases, so a restart loses nothing."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import desk, world
from .config import ConfigError, parse_patch

MAX_BODY = 200_000


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Release(In):
    type: Literal["release"]
    cause: str = Field(max_length=120)
    layer: Literal["platform", "family", "source", "client"]
    target: str | None = Field(None, max_length=60)
    patch: str = Field(max_length=4000)
    settle: bool = False


class Ask(In):
    type: Literal["ask"]
    cause: str = Field(max_length=120)


Log = Annotated[list[Annotated[Release | Ask, Field(discriminator="type")]], Field(max_length=20)]


class Body(In):
    log: Log = []


class CauseBody(Body):
    cause: str = Field(max_length=120)
    patch: str | None = Field(None, max_length=4000)


class StepBody(Body):
    step: Annotated[Release | Ask, Field(discriminator="type")]


class ReplayBody(Body):
    index: int


class TryBody(Body):
    source: str = Field(max_length=60)
    patch: str = Field("", max_length=4000)
    text: str = Field(max_length=60_000)


class StaleLog(Exception):
    pass


def state_of(body: Body) -> desk.State:
    try:
        return desk.after([x.model_dump() for x in body.log])
    except ValueError as e:
        raise StaleLog from e


@asynccontextmanager
async def lifespan(_: FastAPI):
    desk.tonight()
    yield


app = FastAPI(title="Integration fleet fix desk", lifespan=lifespan)


class BodyLimit:
    """Counts bytes as they arrive: a chunked request has no Content-Length to trust."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                return await JSONResponse({"detail": "That is too much text for this demo."}, 413)(scope, receive, send)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


@app.exception_handler(StaleLog)
async def stale(_: Request, __: StaleLog):
    return JSONResponse({"detail": "Your saved steps no longer fit this version of the demo.", "reset": True}, 409)


@app.exception_handler(ValueError)
async def refused(_: Request, e: ValueError):
    if isinstance(e, ConfigError | desk.DeskError):
        return JSONResponse({"detail": str(e)}, 422)
    raise e


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = str(first["loc"][-1]) if first["loc"] else "request"
    long = first["type"] == "string_too_long"
    text = f"The {where} is longer than {first['ctx']['max_length']:,} characters." if long else f"{where}: {first['msg']}"
    return JSONResponse({"detail": text, "reset": "log" in first["loc"]}, 422)


@app.get("/health")
def health():
    return {"status": "ok", "integrations": len(desk.the_world().integrations)}


@app.get("/api/sources")
def sources():
    """A sample file per source for the file test, taken from the night's own files."""
    first = {}
    for it in desk.the_world().integrations.values():
        first.setdefault(it.source, it)
    return [{"id": s, "name": world.SOURCES[s][0], "sample": it.files[-1].text, "client": it.client} for s, it in first.items()]


@app.post("/api/night")
def night(body: Body):
    return desk.night(state_of(body))


@app.post("/api/cause")
def cause(body: CauseBody):
    return desk.cause_view(state_of(body), body.cause, body.patch)


@app.post("/api/prove")
def prove(body: StepBody):
    state, item = state_of(body), body.step
    if item.type != "release":
        raise desk.DeskError("Only an edit can be proved")
    desk.find(state, item.cause)
    patch = parse_patch(item.patch)
    target = desk.target_of(state, item.layer, item.target, item.cause)
    return desk.proof_view(desk.prove(state, item.layer, target, patch, item.settle))


@app.post("/api/step")
def step(body: StepBody):
    """Releases an edit or asks the source, and returns the night as it stands after that."""
    state_of(body)
    if len(body.log) >= 20:
        raise desk.DeskError("Twenty steps are the limit of this demo. Press Reset sample data")
    return desk.night(desk.after([x.model_dump() for x in [*body.log, body.step]]))


@app.post("/api/replay")
def replay(body: ReplayBody):
    state_of(body)
    return desk.replay_again([x.model_dump() for x in body.log], body.index)


@app.post("/api/try")
def try_file(body: TryBody):
    return desk.try_file(state_of(body), body.source, body.patch, body.text)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")

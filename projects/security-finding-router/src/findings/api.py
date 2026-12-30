import re
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .core import SOURCES, Pipeline, Problem, sample_pipeline

app = FastAPI(title="Security finding router")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, Pipeline] = OrderedDict()
MAX_SESSIONS = 200


async def session(x_session: Annotated[str, Header()] = "shared") -> Pipeline:
    """One made-up world per browser, so visitors do not undo each other."""
    key = x_session if re.fullmatch(r"[A-Za-z0-9-]{1,64}", x_session) else "shared"
    pipeline = SESSIONS.pop(key, None) or sample_pipeline()
    SESSIONS[key] = pipeline
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    return pipeline


World = Annotated[Pipeline, Depends(session)]


class Message(BaseModel):
    source: str = Field(max_length=40)
    body: dict


class Assign(BaseModel):
    repo: str = Field(max_length=120)
    service: str = Field(max_length=120)
    who: str = Field(min_length=1, max_length=40)


class Accept(BaseModel):
    who: str = Field(min_length=1, max_length=40)
    approver: str = Field(max_length=40)
    reason: str = Field(max_length=300)
    days: int


class Rescan(BaseModel):
    still_there: bool


class Advance(BaseModel):
    days: int = Field(ge=1, le=365)


@app.exception_handler(Problem)
def problem(_: Request, error: Problem):
    return JSONResponse({"field": error.field, "error": str(error)}, status_code=422)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 8000:
        return JSONResponse({"field": "body", "error": "Send less than 8 kB."}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/robots.txt")
def robots():
    return PlainTextResponse("User-agent: *\nAllow: /\n")


@app.get("/api/formats")
def formats():
    return {name: {"fields": list(spec[:4]), "levels": list(spec[4])} for name, spec in SOURCES.items()}


@app.get("/api/state")
async def state(world: World):
    return world.state()


@app.post("/api/messages")
async def publish(message: Message, world: World):
    world.publish(message.source, message.body)
    return world.state()


@app.post("/api/work")
async def work(world: World):
    handled = world.drain()
    return world.state() | {"handled": handled}


@app.post("/api/assign")
async def assign(body: Assign, world: World):
    world.assign_repo(body.repo, body.service, body.who)
    return world.state()


@app.post("/api/findings/{finding_id}/exception")
async def accept(finding_id: str, body: Accept, world: World):
    world.request_exception(finding_id, body.who, body.approver, body.reason, body.days)
    return world.state()


@app.post("/api/findings/{finding_id}/rescan")
async def rescan(finding_id: str, body: Rescan, world: World):
    world.rescan(finding_id, body.still_there)
    return world.state()


@app.post("/api/advance")
async def advance(body: Advance, world: World):
    world.advance(body.days)
    return world.state()


@app.get("/api/gate/{service}")
async def gate(service: str, world: World):
    return world.gate(service)


@app.post("/api/reset")
async def reset(world: World):
    world.__dict__.update(sample_pipeline().__dict__)
    return world.state()

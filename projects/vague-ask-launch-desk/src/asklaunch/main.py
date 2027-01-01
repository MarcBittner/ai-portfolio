import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import store
from .desk import Conflict, Desk, apply, new_desk, prepare, replay, view
from .requests import BadRequest

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_000_000
MAX_EVENTS = 400
MAX_KEPT = 900_000  # below MAX_BODY, so that the browser can bring the whole desk back in one request


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.start()
    Thread(target=lambda: view(new_desk()), daemon=True).start()  # so the first visitor does not wait for it
    yield


app = FastAPI(title="Vague ask launch desk", lifespan=lifespan)


class Kept(BaseModel):
    id: str = Field(default="", pattern=r"^[a-f0-9]{0,32}$")
    events: list[dict] = Field(default=[], max_length=MAX_EVENTS)


class Step(BaseModel):
    seq: int = Field(ge=0)
    event: dict


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    if request.method in ("POST", "PUT"):
        size = request.headers.get("content-length")
        if size is None or not size.isdigit():
            return JSONResponse({"error": "Send the length of the request"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "That is more than 1 MB. Send fewer requests."}, 413)
    return await call_next(request)


@app.exception_handler(BadRequest)
def bad(_: Request, e: BadRequest):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(Conflict)
def conflict(_: Request, e: Conflict):
    return JSONResponse({"error": str(e)}, 409)


@app.exception_handler(store.Stale)
def stale(_: Request, e: store.Stale):
    return JSONResponse({"error": "This desk was changed in another window. The page now shows the newest state.",
                         "stale": True}, 409)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"error": "The request is not in the agreed form"}, 422)


@app.exception_handler(StarletteHTTPException)
def other(_: Request, e: StarletteHTTPException):
    return JSONResponse({"error": str(e.detail)}, e.status_code)


@app.exception_handler(Exception)
def broken(_: Request, e: Exception):
    return JSONResponse({"error": "Something went wrong here. Nothing was changed. Try again, or reset the sample data."},
                        500)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": "set" if os.environ.get("LLM_GATEWAY_URL") else "none"}


def answer(name: str, events: list[dict], desk: Desk) -> dict:
    return {"id": name, "seq": len(events), "events": events, "desk": view(desk)}


def load(name: str) -> tuple[list[dict], Desk]:
    events = store.events(name)
    if events is None:
        raise HTTPException(404, "This server does not know the desk")
    return events, replay(events)


def room(events: list[dict], event: dict) -> None:
    if len(events) >= MAX_EVENTS:
        raise Conflict("This desk is full. Reset the sample data to go on.")
    if len(json.dumps([*events, event])) > MAX_KEPT:
        raise Conflict("This desk holds too much. Send fewer requests, or reset the sample data.")


def add(name: str, event: dict, seq: int | None = None) -> tuple[list[dict], Desk]:
    events, desk = load(name)
    if seq is not None and seq != len(events):
        raise store.Stale
    event = prepare(desk, event, name)
    room(events, event)
    desk = apply(desk, event)
    store.append(name, len(events) + 1, event)
    return events + [event], desk


@app.post("/api/desks")
def open_desk(kept: Kept) -> dict:
    """A new desk, or one a browser kept while the server was away."""
    desk = replay(kept.events)
    name = kept.id if len(kept.id) == 32 else secrets.token_hex(16)
    if not store.create(name, kept.events):
        events, desk = load(name)
        return answer(name, events, desk)
    return answer(name, kept.events, desk)


@app.get("/api/desks/{name}")
def read_desk(name: str) -> dict:
    return answer(name, *load(name))


@app.delete("/api/desks/{name}")
def forget_desk(name: str) -> dict:
    store.forget(name)
    return {"forgotten": True}


@app.post("/api/desks/{name}/steps")
def step(name: str, body: Step) -> dict:
    return answer(name, *add(name, body.event, body.seq))


@app.post("/api/desks/{name}/requests")
def decide(name: str, row: dict) -> dict:
    """The launched tool: one credit request in, a decision or a hold out. Safe to send twice."""
    for attempt in range(5):
        try:
            events, desk = load(name)
            known = len(desk.live)
            desk = apply(desk, {"kind": "request", "row": row})
            if len(desk.live) > known:
                event = {"kind": "request", "row": row}
                room(events, event)
                store.append(name, len(events) + 1, event)
            break
        except store.Stale:
            if attempt == 4:
                raise
    wanted = str(row["id"]).strip().lower()
    x = next(x for x in view(desk)["live"] if x["row"]["id"].lower() == " ".join(wanted.split()))
    return {"id": x["row"]["id"], "version": x["version"], "decision": x["outcome"], "decided_by": x["who"],
            "possible": x["possible"], "because": x["because"], "waiting_for": [q["title"] for q in x["questions"]]}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))

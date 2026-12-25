import os
from collections import OrderedDict
from contextvars import ContextVar
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from . import ai
from .desk import Desk, Refused, Unknown

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Deployment-aware security answers")
MAX_DESKS = 300
desks: OrderedDict[str, Desk] = OrderedDict()
lock = Lock()
visitor: ContextVar[str] = ContextVar("visitor", default="")


@app.middleware("http")
async def own_desk(request: Request, call_next):
    visitor.set(request.headers.get("x-desk", "")[:64])
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def start_desk() -> Desk:
    desk = desks[visitor.get()] = Desk()
    while len(desks) > MAX_DESKS:
        desks.popitem(last=False)
    return desk


def desk_in_use() -> Desk:
    """The desk of a visitor who has opened the page. A server restart loses it, and a step must not run on a new one."""
    desk = desks.get(visitor.get())
    if desk is None:
        desk = start_desk()
        if visitor.get():
            raise Refused("The sample was restarted, so this step was not done. It is back to Monday morning.")
    desks.move_to_end(visitor.get())
    return desk


class Move(BaseModel):
    model: Literal["saas", "cloud", "onprem", "airgap"]


class Rule(BaseModel):
    rule: str
    on: bool


class Note(BaseModel):
    audience: Literal["CISO", "Architecture review board", "CIO"]


@app.exception_handler(Refused)
def refused(_: Request, e: Refused) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.exception_handler(Unknown)
def unknown(_: Request, e: Unknown) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=404)


@app.exception_handler(HTTPException)
async def lost(request: Request, e: HTTPException):
    if e.status_code == 404 and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/")
    return await http_exception_handler(request, e)


def act(method: str, *args) -> dict:
    with lock:
        return {"message": getattr(desk_in_use(), method)(*args)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/desk")
def desk(customer: str = "harrow") -> dict:
    with lock:
        if visitor.get() not in desks:
            start_desk()
        return desk_in_use().view(customer)


@app.post("/api/customers/{cid}/fix")
def fix(cid: str, topic: str | None = None) -> dict:
    return act("fix", cid, topic)


@app.post("/api/customers/{cid}/send")
def send(cid: str) -> dict:
    return act("send", cid)


@app.post("/api/customers/{cid}/correct")
def correct(cid: str) -> dict:
    return act("correct", cid)


@app.post("/api/customers/{cid}/rule")
def rule(cid: str, body: Rule) -> dict:
    return act("set_rule", cid, body.rule, body.on)


@app.post("/api/customers/{cid}/move")
def move(cid: str, body: Move) -> dict:
    return act("move", cid, body.model)


@app.post("/api/requests/{request_id}/first")
def first(request_id: int) -> dict:
    return act("put_first", request_id)


@app.post("/api/requests/{request_id}/escalate")
def escalate(request_id: int) -> dict:
    return act("escalate", request_id)


@app.post("/api/next-day")
def next_day() -> dict:
    return act("next_day")


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        start_desk()
    return {"message": "Sample data is back to Monday morning."}


@app.post("/api/customers/{cid}/note")
def note(cid: str, body: Note) -> dict:
    # The lock is not held during the model call: it can take seconds and other visitors share the desk.
    with lock:
        c = desk_in_use().customer(cid)
        if not c["letters"]:
            raise Refused("Send a reply first. The note goes with it.")
        letter = c["letters"][0]
        correction = letter["kind"] == "Correction"
        facts = {"customer": c["name"], "model": letter["model"], "answered": len(letter["answers"]),
                 "corrected": len(letter["answers"]) if correction else 0,
                 "withdrawn": [w["topic"] for w in letter["withdrawn"]],
                 "follow": [(f["topic"], f["date"]) for f in letter["follow"]]}
    return ai.note(facts, body.audience)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

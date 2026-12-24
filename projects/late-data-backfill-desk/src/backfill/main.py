"""HTTP surface. The browser keeps the list of published files, so a visitor's warehouse can be built again at any time."""

import hashlib
import os
import re
import textwrap
import threading
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import contract, data, models
from .contract import DeskError
from .desk import DAYS, FULL_STEPS, HABIT, WEEKS, Desk, SimulatedCrash

PLACES = 5
MAX_BODY = 4_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


class Delivery(BaseModel):
    kind: Literal["page_views", "ad_revenue"]
    csv: str = Field(max_length=MAX_BODY)
    unit: Literal["usd", "cents"] = "usd"


class Ask(BaseModel):
    client: str = Field(pattern=r"^[\w-]{8,64}$")
    history: list[Delivery] = Field(default=[], max_length=6)
    delivery: Delivery
    crash: bool = False


def digest(items: list[Delivery]) -> str:
    return hashlib.sha256("\n".join(d.model_dump_json() for d in items).encode()).hexdigest()


class Registry:
    """A few warehouses at a time. The one that was not used for longest makes room for a new visitor."""

    def __init__(self):
        self.desk = Desk()
        self.places: OrderedDict[str, dict] = OrderedDict()
        self.free = threading.Condition()

    @contextmanager
    def use(self, ask: Ask):
        past = digest(ask.history)
        with self.free:
            if not self.free.wait_for(lambda: ask.client in self.places or self._room(), timeout=20):
                raise DeskError("Many people use the desk right now. Try again in a moment.")
            place = self.places.setdefault(ask.client, {"users": 0, "past": None, "file": None, "lock": threading.Lock()})
            self.places.move_to_end(ask.client)
            place["users"] += 1
        try:
            with place["lock"]:
                if place["past"] != past:
                    self._replay(place, ask.history)
                    place["past"], place["file"] = past, None
                yield place
        finally:
            with self.free:
                place["users"] -= 1
                self.free.notify_all()

    def _room(self) -> bool:
        if len(self.places) < PLACES:
            return True
        for client, place in self.places.items():
            if not place["users"]:
                del self.places[client]
                if place.get("ws"):
                    place["ws"].close()
                return True
        return False

    def _replay(self, place: dict, history: list[Delivery]) -> None:
        if place.get("ws"):
            place.pop("ws").close()
        place["past"] = None
        ws = place["ws"] = self.desk.workspace()
        for d in history:
            ws.plan(d.model_dump())
            ws.run()
            ws.prove()
            ws.publish()


registry = Registry()
app = FastAPI(title="Late data desk", docs_url=None, redoc_url=None, openapi_url=None)


class BodyLimit:
    """Reads the whole body first and stops at the limit. A body need not say how long it is."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                text = "This file and the published ones are too large together. Press Reset sample data, or send a smaller file."
                return await JSONResponse({"error": text}, 413)(scope, receive, send)
        whole = [{"type": "http.request", "body": bytes(body), "more_body": False}]

        async def replay():
            return whole.pop() if whole else await receive()

        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(DeskError)
async def desk_error(_: Request, e: DeskError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, __: RequestValidationError):
    return JSONResponse({"error": "The request does not have the fields this desk needs."}, 422)


@app.exception_handler(duckdb.OutOfMemoryException)
async def full(_: Request, __: duckdb.OutOfMemoryException):
    return JSONResponse({"error": "The desk is short of memory. Try again in a moment."}, 503)


@app.exception_handler(Exception)
async def fault(_: Request, __: Exception):
    text = "The desk could not do this. Try again, or press Reset sample data."
    return JSONResponse({"error": text}, 500, {"Cache-Control": "private, no-store"})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {
        "today": str(data.TODAY),
        "days": DAYS,
        "weeks": WEEKS,
        "habit": HABIT,
        "models": models.ORDER,
        "full_steps": FULL_STEPS,
        "samples": data.samples(),
        "columns": contract.COLUMNS,
    }


@app.get("/api/sql/{model}/{day}")
def sql(model: str, day: str):
    if model not in models.ORDER or day not in (WEEKS if model == "article_week" else DAYS):
        raise DeskError("There is no such table or day.")
    text = textwrap.dedent(models.build(model, "warehouse", "stage", "_next", day)).strip()
    return {"sql": re.sub(r"\n\s*\n", "\n", text)}


def planned(place: dict, ask: Ask) -> dict:
    """The plan for this file. It is made again when the file is another one or the server was restarted."""
    file = digest([ask.delivery])
    ws = place["ws"]
    if place["file"] != file or ws.current is None:
        place["file"] = None
        ws.plan(ask.delivery.model_dump())
        place["file"] = file
    return ws.current


@app.post("/api/plan")
def plan(ask: Ask):
    with registry.use(ask) as place:
        place["file"] = None
        return planned(place, ask)


@app.post("/api/run")
def run(ask: Ask):
    with registry.use(ask) as place:
        steps = planned(place, ask)["steps"]
        try:
            return place["ws"].run(crash_at=len(steps) // 2 + 1 if ask.crash and steps else None)
        except SimulatedCrash as e:
            return JSONResponse({"error": str(e), "done": len(place["ws"].done()), "crashed": True}, 409)


@app.post("/api/prove")
def prove(ask: Ask):
    with registry.use(ask) as place:
        planned(place, ask)
        place["ws"].run()
        return place["ws"].prove()


@app.post("/api/publish")
def publish(ask: Ask):
    with registry.use(ask) as place:
        planned(place, ask)
        ws = place["ws"]
        if not ws.proof:
            ws.run()
            ws.prove()
        result = ws.publish()
        place["past"], place["file"] = digest([*ask.history, ask.delivery]), None
        return result


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))

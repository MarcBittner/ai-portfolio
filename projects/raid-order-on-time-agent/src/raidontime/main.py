"""HTTP layer. Nothing a visitor sends is stored: the page keeps its own state and sends it along."""
import asyncio
import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from . import model
from .prompt import LIVE, PLACEHOLDERS, STATUS, BadTemplate, check, names_in, render, truth_line, values_for, write
from .rules import GAME, BadPull, assess, iso
from .sample import NOW, ORDERS, RAIDS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 400_000
BASE = {o["id"]: o for o in ORDERS}


class AsciiJSON(JSONResponse):
    """A visitor can send half a character, which UTF-8 cannot carry; escaped JSON can."""
    def render(self, content) -> bytes:
        return json.dumps(content, separators=(",", ":")).encode()


app = FastAPI(title="Raid order on-time agent")


def _in_range(t: datetime) -> datetime:
    t = (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)
    if not 2015 <= t.year <= 2039:
        raise ValueError("use a year from 2015 to 2039")
    return t


Moment = Annotated[datetime, AfterValidator(_in_range)]


class Change(BaseModel):
    """What the visitor changed on one order."""
    model_config = ConfigDict(extra="forbid")
    target: int | None = Field(None, ge=1, le=200)
    run_minutes: int | None = Field(None, ge=5, le=1440)
    placed: Moment | None = None
    promised: Moment | None = None
    now: Moment | None = None
    sessions: list[tuple[Moment, Moment]] | None = Field(None, max_length=40)
    pull: Any = None
    opened: bool = False
    pulled_again: bool = False


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: str
    changes: dict[str, Change] = {}
    only: list[str] | None = Field(None, max_length=len(ORDERS))


class Refusal(Exception):
    def __init__(self, status: int, message: str, **more):
        self.status, self.body = status, {"error": message} | more


@app.exception_handler(Refusal)
async def refused(_: Request, e: Refusal):
    return AsciiJSON(e.body, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    names = {"target": "Runs bought", "run_minutes": "Minutes per run", "placed": "Order placed",
             "promised": "Promised by", "now": "Clock", "sessions": "Booked hours"}
    field = next((names[p] for p in first["loc"] if p in names), "Request")
    return AsciiJSON({"error": f"{field}: {first['msg'].removeprefix('Value error, ')}."}, 422)


@app.middleware("http")
async def limit(request: Request, call_next):
    size = 0
    if request.method == "POST":
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return AsciiJSON({"error": f"That is more than {MAX_BODY // 1000} KB. Paste a shorter pull."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


def changed(id: str, change: Change | None) -> dict:
    order = copy.deepcopy(BASE[id])
    if change is None:
        return order
    for name in ("target", "run_minutes"):
        if getattr(change, name) is not None:
            order[name] = getattr(change, name)
    for name in ("placed", "promised", "now"):
        if getattr(change, name) is not None:
            order[name] = iso(getattr(change, name))
    if change.sessions is not None:
        if any(b <= a for a, b in change.sessions):
            raise Refusal(422, "Booked hours: each block must end after it starts.", order=id)
        order["sessions"] = [[iso(a), iso(b)] for a, b in change.sessions]
    if order["promised"] <= order["placed"]:
        raise Refusal(422, "Promised by: this must be later than Order placed.", order=id)
    if change.pulled_again:
        order["pulls"][-1]["at"] = order["now"]
    if change.opened and order["opened"]:
        order["pulls"].append({"at": order["now"], "body": order["opened"]})
    if change.pull is not None:
        if not isinstance(change.pull, dict):
            raise Refusal(422, "The pull must be a JSON object, starting with a curly brace.", order=id)
        order["pulls"].append({"at": order["now"], "body": change.pull})
    return order


async def answer(ask: Ask) -> list[dict]:
    try:
        names_in(ask.template)
    except BadTemplate as e:
        raise Refusal(422, str(e)) from e
    ids = list(BASE) if ask.only is None else ask.only
    if any(i not in BASE for i in [*ids, *ask.changes]):
        raise Refusal(422, "There is no such order.")
    gate = asyncio.Semaphore(model.AT_ONCE)

    async def one(client, id):
        order = changed(id, ask.changes.get(id))
        try:
            facts = assess(order)
        except BadPull as e:
            raise Refusal(422, str(e), order=id) from e
        values = values_for(order, facts)
        prompt = render(ask.template, values)
        said, why = await model.ask(client, gate, prompt)
        status, reply = said or write(ask.template, values)
        return {"id": id, "facts": facts, "truth": truth_line(facts), "prompt": prompt, "status": status, "reply": reply,
                "problems": check(status, reply, facts), "writer": "model" if said else "rules", "why_rules": why,
                "sessions": order["sessions"], "placed": order["placed"], "opened": order["opened"] is not None
                and facts["pull"]["error"] == "private"}

    async with httpx.AsyncClient(timeout=model.WAIT_S) as client:
        return await asyncio.gather(*(one(client, i) for i in ids))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    keep = ("id", "game", "title", "unit", "target", "run_minutes", "placed", "promised", "now", "sessions", "question",
            "pro_log", "opened")
    return {
        "now": NOW, "template": LIVE, "placeholders": PLACEHOLDERS, "statuses": STATUS, "model": model.connected(),
        "raids": RAIDS,
        "orders": [{k: o[k] for k in keep} | {
            "game_name": GAME[o["game"]],
            "pull": next(p["body"] for p in reversed(o["pulls"]) if p["body"].get("ErrorCode", 1) == 1),
        } for o in ORDERS]}


@app.post("/api/replay")
async def replay(ask: Ask):
    return AsciiJSON({"results": await answer(ask)})


@app.post("/api/publish")
async def publish(ask: Ask):
    """A prompt goes live only when every reply on the ten orders passes. Checked here, not in the page."""
    ask.only = None
    results = await answer(ask)
    wrong = [r["id"] for r in results if r["problems"]]
    if wrong:
        raise Refusal(409, f"Not put live. The reply is still wrong on {', '.join(wrong)}.", wrong=wrong)
    return AsciiJSON({"results": results})


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")

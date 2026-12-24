import asyncio
import contextlib
import os
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .room import Refused, Room

app = FastAPI(title="Harness diagram merge check")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
KEY = re.compile(r"^[a-z0-9]{8,24}$")
SEATS = ("harness", "payload")
MAX_ROOMS = 60
MAX_SEATS = 8
MODEL_CALLS_PER_DAY = 300


class Seat:
    """One open connection. State is sent newest-first: a slow reader skips revisions, it never queues them."""

    def __init__(self, ws: WebSocket, client: str, seat: str):
        self.ws, self.client, self.seat = ws, client, seat
        self.selected: str | None = None
        self.replies: list[dict] = []
        self.wake = asyncio.Event()


class Hall:
    def __init__(self):
        self.rooms: dict[str, Room] = {}
        self.seats: dict[str, list[Seat]] = {}
        self.used: dict[str, float] = {}

    def open(self, key: str) -> Room:
        if key not in self.rooms:
            if len(self.rooms) >= MAX_ROOMS:
                idle = [k for k in self.rooms if not self.seats.get(k)]
                if not idle:
                    raise Refused("Every demo drawing is in use. Try again in a minute")
                oldest = min(idle, key=lambda k: self.used[k])
                for table in (self.rooms, self.seats, self.used):
                    table.pop(oldest, None)
            self.rooms[key] = Room(key)
        self.used[key] = time.monotonic()
        return self.rooms[key]

    def get(self, key: str) -> Room:
        if key not in self.rooms:
            raise HTTPException(404, "This drawing is no longer open. Reload the page")
        return self.open(key)

    def changed(self, key: str) -> None:
        for s in self.seats.get(key, []):
            s.wake.set()


hall = Hall()
calls = {"day": None, "count": 0}


async def send_state(seat: Seat, room: Room) -> None:
    while True:
        await seat.wake.wait()
        seat.wake.clear()
        replies, seat.replies = seat.replies, []
        others = [{"seat": s.seat, "selected": s.selected} for s in hall.seats[room.key] if s is not seat]
        await seat.ws.send_json({"type": "state", "peers": others, **room.view()})
        for r in replies:
            await seat.ws.send_json(r)


def handle(room: Room, seat: Seat, msg: dict) -> None:
    kind = msg.get("type")
    if kind == "select":
        key = msg.get("key")
        seat.selected = key if isinstance(key, str) and (key in room.doc["wires"] or key in room.doc["nodes"]) else None
        return
    if msg.get("epoch") != room.epoch:
        seat.replies.append({"type": "error", "text": "The drawing was reset. That edit was not applied"})
        return
    try:
        if kind == "edits":
            ops = msg.get("ops")
            if not isinstance(ops, list) or not all(isinstance(o, dict) for o in ops):
                raise Refused("That message could not be read")
            seat.replies.append({"type": "ack", "results": room.land(seat.client, seat.seat, ops)})
        elif kind == "resolve":
            room.resolve(seat.client, seat.seat, msg.get("held"), msg.get("choice"), msg.get("seen"))
    except Refused as e:
        ids = [o.get("id") for o in msg["ops"] if isinstance(o, dict)] if isinstance(msg.get("ops"), list) else []
        seat.replies.append({"type": "error", "text": str(e), "ids": ids})


@app.websocket("/ws/{key}")
async def connect(ws: WebSocket, key: str, client: str = "", seat: str = "") -> None:
    await ws.accept()
    if not KEY.match(key) or not KEY.match(client) or seat not in SEATS:
        await ws.close(4400, "Unknown drawing or seat")
        return
    try:
        room = hall.open(key)
        if len(hall.seats.get(key, [])) >= MAX_SEATS:
            raise Refused(f"This drawing already has {MAX_SEATS} people on it")
    except Refused as e:
        await ws.close(4429, str(e))
        return
    me = Seat(ws, client, seat)
    hall.seats.setdefault(key, []).append(me)
    hall.changed(key)
    writer = asyncio.create_task(send_state(me, room))
    try:
        while True:
            msg = await ws.receive_json()
            if isinstance(msg, dict):
                handle(room, me, msg)
                hall.used[key] = time.monotonic()
                hall.changed(key)
    except (WebSocketDisconnect, ValueError, KeyError, RuntimeError):
        with contextlib.suppress(RuntimeError, WebSocketDisconnect):
            await ws.close()
    finally:
        writer.cancel()
        with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
            await writer
        hall.seats[key].remove(me)
        hall.changed(key)


class At(BaseModel):
    rev: int
    epoch: str = Field(max_length=40)


class FixAsk(At):
    leave: str = Field(default="", max_length=80)


class Act(At):
    seat: str = Field(pattern="^(harness|payload)$")


class Pick(Act):
    client: str = Field(pattern="^[a-z0-9]{8,24}$")
    option: str = Field(max_length=20)


def current(key: str, at: At) -> Room:
    room = hall.get(key)
    if at.epoch != room.epoch or at.rev != room.rev:
        raise HTTPException(409, f"The drawing moved to revision {room.rev}. Read it and try again")
    return room


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/info")
def info() -> dict:
    return {"model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/rooms/{key}")
async def state(key: str) -> dict:
    return hall.get(key).view()


@app.post("/api/rooms/{key}/reset")
async def reset(key: str) -> dict:
    room = hall.get(key)
    room.reset()
    hall.changed(key)
    return {"epoch": room.epoch}


@app.post("/api/rooms/{key}/fix")
async def fix(key: str, ask: FixAsk) -> dict:
    room = current(key, ask)
    if not room.solved["findings"]:
        raise HTTPException(409, "Nothing to fix: every rule passes")
    labels = {w["label"]: k for k, w in room.doc["wires"].items()}
    named = {m.upper() for m in re.findall(r"[A-Za-z]+\d+|[^\s,;]+", ask.leave)} - {"AND"}
    if unknown := sorted(named - set(labels)):
        raise HTTPException(422, f"No wire called {unknown[0]} on this drawing")
    today = datetime.now(UTC).date()
    if calls["day"] != today:
        calls.update(day=today, count=0)
    calls["count"] += 1
    extra = {"chat": over_limit} if calls["count"] > MODEL_CALLS_PER_DAY else {}
    found = await run_in_threadpool(ai.propose, room.doc, {labels[n] for n in named}, key, **extra)
    current(key, ask)
    room.proposal = {**found, "rev": room.rev}
    return room.proposal


def over_limit(*_) -> tuple[str, str]:
    raise RuntimeError("daily model limit reached")


def settle(act) -> None:
    try:
        act()
    except Refused as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/rooms/{key}/apply")
async def apply_fix(key: str, pick: Pick) -> dict:
    room = current(key, pick)
    settle(lambda: room.apply_option(pick.client, pick.seat, pick.rev, pick.option))
    hall.changed(key)
    return {"rev": room.rev}


@app.post("/api/rooms/{key}/release")
async def release(key: str, act: Act) -> dict:
    room = current(key, act)
    settle(lambda: room.release(act.seat, act.rev))
    hall.changed(key)
    return {"rev": room.rev}


@app.get("/api/rooms/{key}/wire-list.csv")
async def wire_list(key: str) -> Response:
    room = hall.get(key)
    if not room.released:
        raise HTTPException(409, "No revision has been released yet")
    return Response(room.released["csv"], media_type="text/csv", headers={
        "content-disposition": f'attachment; filename="wire-list-rev-{room.released["rev"]}.csv"'})


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

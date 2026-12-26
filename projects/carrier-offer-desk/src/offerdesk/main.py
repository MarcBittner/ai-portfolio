import functools
import hashlib
import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .desk import evaluate, lane_of
from .learn import BadLog
from .reader import read
from .replay import Replay, Settings, replay
from .sample import CALL_LIST, listed, next_reply, sample_state
from .shapes import Carrier, Desk, Reply, State

MAX_BODY = 120_000
app = FastAPI(title="Carrier offer desk")
_replays = threading.BoundedSemaphore(1)
_queue = threading.BoundedSemaphore(8)  # a longer line would outlast the page's patience


class Answer(BaseModel):
    state: State
    desk: Desk


class Send(BaseModel):
    state: State
    offer: int = Field(ge=1, le=99_999)


class Paste(Send):
    text: str = Field(min_length=1, max_length=700)
    carrier: Carrier


class Trial(BaseModel):
    state: State
    settings: Settings


LABELS = {"miss_cost": "The cost of a missed pickup", "customer_pays": "What the customer pays", "margin_pct": "The margin to keep",
          "minutes_per_call": "Minutes per call", "miles": "Miles", "lane": "The lane", "log": "The offer log", "text": "The reply",
          "name": "The carrier's name", "authority_days": "The age of the authority", "cargo_cover": "The cargo insurance",
          "offer": "The offer", "amount": "The amount", "replies": "The list of replies", "start": "The start time",
          "cover_by": "The cover-by time", "pickup": "The pickup time", "broken_per_100": "Broken days in 100",
          "tight_pct": "The rise on a tight day", "loose_pct": "The fall on a loose day", "misread_pct": "Replies misread",
          "no_truck_pct": "Carriers without a truck", "ask_room_pct": "Room in a carrier's ask", "ladder_step": "The ladder step", "upkeep": "The upkeep of a part",
          "loads": "The number of loads"}


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "value_error":
        return JSONResponse({"detail": first["msg"].removeprefix("Value error, ")}, 422)
    field = next((LABELS[p] for p in reversed(first["loc"]) if p in LABELS), "The request")
    return JSONResponse({"detail": f"{field} is not usable: {first['msg'][0].lower()}{first['msg'][1:]}."}, 422)


@app.exception_handler(BadLog)
async def bad_log(_: Request, e: BadLog):
    return JSONResponse({"detail": str(e)}, 422)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request has no length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this desk reads at once."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def visitor(request: Request) -> str:
    """The gateway counts calls per visitor. It gets a scrambled address, not the address."""
    address = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    return hashlib.sha256(f"offer-desk:{address}".encode()).hexdigest()[:16]


def answer(state: State) -> Answer:
    return Answer(state=state, desk=evaluate(state))


def add(state: State, reply: Reply) -> Answer:
    return answer(state.model_copy(update={"replies": [*state.replies, reply]}))


@app.get("/health")
def health():
    return {"ok": True, "reader": "model" if os.environ.get("LLM_GATEWAY_URL") else "rules"}


@app.get("/api/sample")
def sample() -> Answer:
    return answer(sample_state(started=True))


@app.post("/api/desk")
def desk(state: State) -> Answer:
    return answer(state)


def room(state: State) -> None:
    if len(state.replies) >= 40:
        raise HTTPException(409, "This load already has 40 replies. Press Reset sample data to start over.")
    if not evaluate(state).calls_left:
        raise HTTPException(409, "There is no time for another call before the cover-by time.")


@app.post("/api/send")
def send(body: Send, request: Request) -> Answer:
    room(body.state)
    if listed(body.state) >= len(CALL_LIST):
        raise HTTPException(409, "The sample call list is used up. Paste a reply of your own, or press Reset sample data.")
    return add(body.state, next_reply(body.state, body.offer, visitor=visitor(request)))


@app.post("/api/read")
def paste(body: Paste, request: Request) -> Answer:
    room(body.state)
    load = body.state.load
    got = read(body.text, offer=body.offer, usual=lane_of(body.state.log).rate, miles=load.miles, pickup=load.pickup,
               visitor=visitor(request))
    return add(body.state, Reply(carrier=body.carrier, offer=body.offer, text=body.text, reading=got))


@functools.lru_cache(maxsize=32)
def _run(log: str, settings: str, calls: int, miss: int) -> Replay:
    return replay(lane_of(log), Settings.model_validate_json(settings), calls, miss)


@app.post("/api/replay")
def trial(body: Trial) -> Replay:
    load = body.state.load
    calls = max(1, min(10, (load.cover_by - load.start) // load.minutes_per_call))
    if not _queue.acquire(blocking=False):
        raise HTTPException(503, "Other visitors are replaying loads right now. Press Replay the loads again in a moment.")
    try:
        with _replays:
            return _run(body.state.log, body.settings.model_dump_json(), calls, load.miss_cost)
    finally:
        _queue.release()


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))

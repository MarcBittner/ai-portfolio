"""Stateless API: every request carries its own files and settings, so a restart or a second visitor changes nothing."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import sample
from .engine import CANDIDATES, CHOICES, LABELS, BadInput, Settings, advise, load, replay, verdict
from .repair import handover, plan, send

MAX_BODY = 2_000_000
app = FastAPI(title="Scribe note right chart", docs_url=None, redoc_url=None, openapi_url=None)


class Files(BaseModel):
    feed: str
    recordings: str
    visits: str = ""


class DayOne(BaseModel):
    files: Files | None = None
    day_one: Settings


class Replay(DayOne):
    settings: Settings
    limit: int = Field(ge=0, le=400)


class Progress(BaseModel):
    delivered: list[str] = Field(default=[], max_length=1000)
    confirmed: list[str] = Field(default=[], max_length=1000)


class Send(DayOne, Progress):
    drop_at: int | None = Field(default=None, ge=1, le=1000)


class Handover(Replay, Progress):
    pass


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal():
            return JSONResponse({"detail": "Send the length of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "The files are too large. The limit is 2 MB together."}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"][1:] if isinstance(x, str))
    return JSONResponse({"detail": f"{where or 'Request'}: {first['msg']}."}, 422)


@app.exception_handler(BadInput)
async def bad_input(_: Request, e: BadInput):
    return JSONResponse({"detail": str(e)}, 422)


def _day(files: Files | None) -> dict:
    return load(files.feed, files.recordings, files.visits) if files else load(*sample.FILES)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"files": dict(zip(("feed", "recordings", "visits"), sample.FILES, strict=True)), "day_one": sample.DAY_ONE,
            "choices": {k: [{"value": v, "label": t} for v, t in o.items()] for k, o in CHOICES.items()}, "labels": LABELS, "query": CANDIDATES}


@app.post("/api/replay")
def post_replay(q: Replay):
    day = _day(q.files)
    run, first, todo = replay(day, q.settings), replay(day, q.day_one), plan(day, q.day_one)
    return {"run": run, "verdict": verdict(run, q.limit), "first": {**{k: first[k] for k in ("counts", "accepted", "total")},
                      "outcomes": {n["id"]: n["outcome"] for n in first["notes"]}},
            "repair": {"messages": [m | {"status": "waiting", "ack": ""} for m in todo["messages"]], "by_hand": todo["by_hand"]},
            **advise(day, q.settings)}


@app.post("/api/send")
def post_send(q: Send):
    return send(_day(q.files), q.day_one, q.delivered, q.confirmed, q.drop_at)


@app.post("/api/handover")
def post_handover(q: Handover):
    return {"text": handover(_day(q.files), q.day_one, q.settings, q.limit, q.delivered, q.confirmed)}


@app.api_route("/api/{path:path}", methods=["GET", "POST"])
def no_route(path: str):
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))

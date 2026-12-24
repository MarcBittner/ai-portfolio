import os
import threading
from contextlib import asynccontextmanager, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import example, sample
from .data import MAX_CSV, DataError, Dataset, read_csv
from .note import handover_note
from .plan import Roster, choose
from .query import evaluate
from .replay import alerts, check, replay_service
from .suggest import gateway, suggest
from .terraform import MAX_FILE, TerraformError, read

MAX_BODY = 2 * MAX_CSV + 1_000_000


class Service(BaseModel):
    name: str = Field(pattern=r"^[\w.-]{1,60}$")
    about: str = Field("", max_length=200)
    team: str = Field("", max_length=60)
    tier: Literal[1, 2, 3]
    hours: float = Field(ge=0, le=500)
    terraform: str = Field(max_length=MAX_FILE)


class RosterIn(BaseModel):
    sre: int = Field(ge=0, le=50)
    borrowed: int = Field(ge=0, le=50)
    hours: float = Field(ge=0, le=2000)
    nights_per_month: float = Field(ge=0, le=31)
    goal: Literal["hours", "tier"] = "hours"


class Own(BaseModel):
    metrics: str = Field(max_length=MAX_CSV)
    incidents: str = Field(max_length=MAX_CSV)


class Board(BaseModel):
    services: list[Service] = Field(min_length=1, max_length=12)
    roster: RosterIn
    own: Own | None = None


class OneService(BaseModel):
    service: Service
    own: Own | None = None


class OneIncident(OneService):
    incident: str = Field(max_length=100)


class OneChart(OneIncident):
    monitor: str = Field(max_length=200)


@asynccontextmanager
async def lifespan(_):
    # The first visitor starts the container, so the sample is prepared while the page still loads.
    threading.Thread(target=_sample, daemon=True).start()
    yield


app = FastAPI(title="Pager takeover gate", lifespan=lifespan)
preparing = threading.Lock()
heavy = threading.BoundedSemaphore(2)
asking = threading.BoundedSemaphore(3)
model = gateway()


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if request.method == "POST" and not (size.isdigit() and int(size) <= MAX_BODY):
        return JSONResponse({"detail": "The request is too large. Each CSV may have 2 MB."}, 413)
    return await call_next(request)


@app.exception_handler(DataError)
async def bad_data(_, e: DataError):
    return JSONResponse({"detail": str(e)}, 422)


def _data(own: Own | None) -> Dataset:
    return read_csv(own.metrics, own.incidents) if own else _sample()


def _sample() -> Dataset:
    with preparing:
        _shipped()
    return sample.dataset()


@contextmanager
def _turn():
    if not heavy.acquire(timeout=30):
        raise HTTPException(429, "Many people are replaying right now. Try again in a moment.")
    try:
        yield
    finally:
        heavy.release()


def _ask_model(messages):
    """Waits for the model without its turn, because a slow model must not stop anyone's replay."""
    heavy.release()
    try:
        return model(messages)
    finally:
        heavy.acquire()


@lru_cache(maxsize=1)
def _shipped() -> dict:
    """Alerts of the sample monitors as they ship. Only these are kept: edited files are replayed and forgotten."""
    out = {}
    for s in sample.services():
        for m in read(s["terraform"]).monitors:
            q, _ = check(m)
            if q:
                out[repr(m)] = alerts(m, q, sample.dataset())
    return out


def _alerts(m, q, data):
    known = _shipped().get(repr(m)) if data is sample.dataset() else None
    return alerts(m, q, data) if known is None else known


def _replay(s: Service, data: Dataset) -> dict:
    try:
        file, broken = read(s.terraform), ""
    except TerraformError as e:
        file, broken = read(""), str(e)
    r = replay_service(s.name, s.tier, file, data, _alerts)
    if broken:
        r["blockers"] = [{"kind": "cannot read", "text": broken, "line": None}]
        r["ready"] = False
    return r | {"hours": s.hours, "team": s.team, "about": s.about}


def _board(b: Board) -> dict:
    if len({s.name for s in b.services}) != len(b.services):
        raise HTTPException(422, "Two services have the same name.")
    data = _data(b.own)
    known = {s.name for s in b.services}
    if stray := sorted({i.service for i in data.incidents} - known):
        raise HTTPException(422, f"The incidents name a service that is not on the board: {', '.join(stray)[:200]}")
    services = [_replay(s, data) for s in b.services]
    plan = choose(services, Roster(**b.roster.model_dump()), data.days)
    incidents = [i | {"service": s["name"]} for s in services for i in s["incidents"]]
    missed = [i for i in incidents if i["status"] != "paged"]
    return {"services": services, "plan": plan, "minutes": data.minutes, "days": data.days,
            "from": f"{data.start:%d %b %Y}", "to": f"{data.clock(data.minutes - 1):%d %b %Y}",
            "totals": {"incidents": len(incidents), "missed": len(missed), "pages": sum(s["pages"] for s in services)}}


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return {"services": sample.services(), "roster": sample.ROSTER, "model": model is not None}


@app.get("/api/example")
def get_example():
    return example.pack()


@app.post("/api/replay")
def post_replay(b: Board):
    with _turn():
        return _board(b)


@app.post("/api/note", response_class=PlainTextResponse)
def post_note(b: Board):
    with _turn():
        return handover_note(_board(b), b.roster.model_dump())


@app.post("/api/chart")
def post_chart(b: OneChart):
    """What the monitor compared, minute by minute, around one incident."""
    with _turn():
        data = _data(b.own)
        inc = _incident(b, data)
        m = next((m for m in _read(b.service).monitors if m.key == b.monitor), None)
        if m is None:
            raise HTTPException(404, f"The file has no monitor {b.monitor}")
        q, problem = check(m)
        if problem:
            raise HTTPException(422, f"{m.key}: {problem}")
        try:
            values = evaluate(q, data, m.full_window)
            found = alerts(m, q, data)
        except ValueError as e:
            raise HTTPException(422, f"{m.key}: {e}") from None
    lo, hi = max(0, inc.start - 45), min(data.minutes, max(inc.end, inc.reported) + 30)
    step = -(-(hi - lo) // 360)
    high = q.op.startswith(">")

    def shape(v):
        part = v[lo:hi]
        # Keep the worst minute of each step, so that thinning cannot hide a crossing.
        out = []
        for i in range(0, len(part), step):
            bit = part[i:i + step]
            bit = bit[~np.isnan(bit)]
            out.append(None if not len(bit) else round(float(bit.max() if high else bit.min()), 4))
        return out

    def worst(v):
        part = v[inc.start:inc.end]
        part = part[~np.isnan(part)]
        return 0 if not len(part) else float(part.max() if high else -part.min())

    groups = sorted(values.items(), key=lambda kv: -worst(kv[1]))[:8]
    return {"from": lo, "step": step, "query": m.query, "op": q.op, "threshold": q.threshold,
            "unit_hint": f"{q.agg} over {q.window} min", "groups": [{"name": ", ".join(k) or "all", "values": shape(v)}
                                                                      for k, v in groups],
            "start": inc.start, "end": inc.end, "reported": inc.reported, "reported_by": inc.reported_by,
            "clock0": f"{data.clock(lo):%Y-%m-%dT%H:%M}",
            "alerts": [{"at": a.at, "event": a.event, "group": a.group, "pages": a.pages}
                       for a in sorted(found, key=lambda a: a.at) if lo <= a.at < hi][:50]}


@app.post("/api/suggest")
def post_suggest(b: OneIncident):
    if not asking.acquire(timeout=30):
        raise HTTPException(429, "Too many suggestions at once. Try again in a moment.")
    try:
        with _turn():
            data = _data(b.own)
            _incident(b, data)
            return suggest(b.service.name, b.service.tier, _read(b.service), data, b.incident, model and _ask_model)
    finally:
        asking.release()


def _incident(b: OneIncident, data: Dataset):
    inc = next((i for i in data.incidents if i.id == b.incident and i.service == b.service.name), None)
    if inc is None:
        raise HTTPException(404, f"{b.service.name} has no incident {b.incident}")
    return inc


def _read(s: Service):
    try:
        return read(s.terraform)
    except TerraformError as e:
        raise HTTPException(422, str(e)) from None


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))

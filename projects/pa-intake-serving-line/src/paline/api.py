from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import samples
from .engine import Line, benchmark
from .parsers import BadInput

HERE = Path(__file__).parent
MAX_SESSIONS = 300

app = FastAPI(title="Prior authorization intake line", docs_url="/docs")
sessions: OrderedDict[str, Line] = OrderedDict()
lock = Lock()


def line(session: str) -> Line:
    if not re.fullmatch(r"[a-z0-9-]{8,40}", session):
        raise HTTPException(400, "x-session: is not in the expected form")
    found = sessions.get(session) or Line()
    sessions[session] = found
    sessions.move_to_end(session)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    return found


class Intake(BaseModel):
    source: str = Field(pattern="^(edi|mainframe|fax)$")
    text: str = Field(min_length=1, max_length=4000)


class Run(BaseModel):
    model_down: bool = False
    model_slow: bool = False
    crash_after_write: bool = False
    batch: int = Field(4, ge=1, le=32)


class Decision(BaseModel):
    key: str = Field(max_length=60)
    decision: str = Field(pattern="^(approve|pend)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/samples")
def get_samples():
    return {"samples": samples.SAMPLES, "bad_trailer": samples.BAD_TRAILER, "drift": samples.DRIFT, "outage": samples.OUTAGE}


@app.get("/api/benchmark")
def get_benchmark(per_s: int = 60):
    return benchmark(min(max(per_s, 1), 500))


@app.get("/api/state")
def get_state(x_session: str = Header()):
    with lock:
        return line(x_session).state()


@app.post("/api/intake")
def intake(body: Intake, x_session: str = Header()):
    with lock:
        current = line(x_session)
        try:
            result = current.submit(body.source, body.text)
        except BadInput as e:
            raise HTTPException(422, str(e)) from None
        return {"result": result, "state": current.state()}


@app.post("/api/run")
def run(body: Run, x_session: str = Header()):
    with lock:
        current = line(x_session)
        current.run(body.model_dump(exclude={"batch"}), body.batch)
        return {"state": current.state()}


@app.post("/api/review")
def review(body: Decision, x_session: str = Header()):
    with lock:
        current = line(x_session)
        if body.key not in current.review:
            raise HTTPException(404, "key: is not waiting for review")
        current.decide(body.key, body.decision)
        return {"state": current.state()}


@app.post("/api/replay")
def replay(x_session: str = Header()):
    with lock:
        current = line(x_session)
        current.replay()
        return {"state": current.state()}


@app.post("/api/reset")
def reset(x_session: str = Header()):
    with lock:
        line(x_session)
        sessions[x_session] = Line()
        return {"state": sessions[x_session].state()}

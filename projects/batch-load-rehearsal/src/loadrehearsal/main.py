"""Stateless by design: the browser holds the visitor's files, rule and decisions and sends them each time."""

import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, feeds, note, sample

app = FastAPI(title="Batch load rehearsal")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_500_000
CALLS_PER_HOUR, CALLS_PER_DAY = 20, 300
_calls: dict[str, deque] = defaultdict(deque)
_day: deque = deque()


class File(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    feed: Literal["planning", "filling", "lab", "coldstore", "complaints"]
    text: str = Field(max_length=200_000)


class Workspace(BaseModel):
    files: list[File] = Field(max_length=20)
    rule: str = Field(max_length=10_000)
    decisions: dict[str, str] = Field(default_factory=dict, max_length=200)
    loaded: bool = False


class NoteRequest(Workspace):
    batch_id: str = Field(max_length=20)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST" and int(request.headers.get("content-length") or MAX_BODY + 1) > MAX_BODY:
        return JSONResponse({"detail": "That is more than this demo takes. Send a smaller sample."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"detail": f"Cannot use this input: {where}: {first['msg']}"}, 422)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {
        "files": sample.tonight(),
        "rules": [{"id": k, **v} for k, v in sample.RULES.items()],
        "earlier": sample.earlier(),
        "feeds": [
            {
                "id": k,
                "label": v["label"],
                "how": v["how"],
                "columns": list(v["columns"]),
                "dropped": [c for c, t in v["columns"].items() if t == "drop"],
            }
            for k, v in feeds.FEEDS.items()
        ],
        "answers_sql": engine.ANSWERS,
    }


def run(w: Workspace) -> dict:
    names = [f.name for f in w.files]
    if len(set(names)) != len(names):
        raise HTTPException(422, "Two of tonight's files have the same name. Rename one.")
    try:
        return engine.rehearse([f.model_dump() for f in w.files], w.rule, w.decisions, w.loaded)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    except engine.Busy:
        raise HTTPException(429, "Other visitors are running rehearsals. Try again in a few seconds.") from None


@app.post("/api/rehearse")
def rehearse(w: Workspace) -> dict:
    return run(w)


@app.post("/api/load")
def load(w: Workspace) -> dict:
    report = run(w)
    if not report["can_load"]:
        raise HTTPException(409, "Not loaded: the rehearsal still has wrong records or open questions.")
    return report


@app.post("/api/note")
def write_note(n: NoteRequest, request: Request) -> dict:
    report = run(n)
    if n.loaded and not report["can_load"]:
        raise HTTPException(409, "This load never passed its rehearsal.")
    batch = next((b for b in report["batches"] if b["batch_id"] == n.batch_id), None)
    facts = note.facts(batch, n.loaded) if batch else None
    if not facts:
        raise HTTPException(404, "Production holds nothing about this batch.")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else ""
    )
    return note.write(facts, visitor, may_call(visitor))


def may_call(visitor: str) -> bool:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return False
    now = time.time()
    if len(_calls) > 5000:
        _calls.clear()
    mine = _calls[visitor]
    while mine and mine[0] < now - 3600:
        mine.popleft()
    while _day and _day[0] < now - 86400:
        _day.popleft()
    if len(mine) >= CALLS_PER_HOUR or len(_day) >= CALLS_PER_DAY:
        return False
    mine.append(now)
    _day.append(now)
    return True


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

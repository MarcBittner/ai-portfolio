import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note
from .changes import diff
from .check import approve, check
from .design import Design, DesignError, Test, dump, load
from .rules import BOOK, LIMITS
from .samples import SAMPLES

MAX_BODY = 500_000
WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="AI approval re-check desk")
Yaml = Annotated[str, Field(max_length=20_001)]


class Limits(BaseModel):
    refund: float = Field(LIMITS["refund"], ge=0, le=1_000_000)
    keep_days: int = Field(LIMITS["keep_days"], ge=0, le=3650)
    weeks: int = Field(LIMITS["weeks"], ge=1, le=104)


class Result(BaseModel):
    kind: Test
    score: float = Field(ge=0, le=1)
    facts: dict[str, str] = Field(max_length=400)


class State(BaseModel):
    approved: Yaml
    now: Yaml
    results: list[Result] = Field(default_factory=list, max_length=20)


class Ask(State):
    limits: Limits = Limits()
    volumes: dict[str, Annotated[float, Field(ge=0, le=1e8)]] = Field(default_factory=dict, max_length=30)


class Queue(BaseModel):
    limits: Limits = Limits()
    states: dict[str, State] = Field(default_factory=dict, max_length=len(SAMPLES))


class Note(BaseModel):
    approved: Yaml
    now: Yaml
    note: str = Field(max_length=2000)


class CapBody:
    """Refuses a body over the cap, also when no length was announced."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return None
            size += len(msg.get("body", b""))
            if size > MAX_BODY:
                return await JSONResponse({"error": "That is over 500 KB, more than this page takes."}, 413)(scope, receive, send)
            parts.append(msg.get("body", b""))
            more = msg.get("more_body", False)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(parts), "more_body": False}

        return await self.inner(scope, again, send)


app.add_middleware(CapBody)


@app.exception_handler(DesignError)
async def bad_design(_: Request, e: DesignError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError):
    err = e.errors()[0]
    where = " / ".join(str(x) for x in err["loc"] if x != "body")
    return JSONResponse({"error": f"{where}: {err['msg']}."}, 422)


def both(ask) -> tuple[Design, Design]:
    out = []
    for title, text in (("Approved version", ask.approved), ("Version now", ask.now)):
        try:
            out.append(load(text))
        except DesignError as e:
            raise DesignError(f"{title}: {e}") from e
    return out[0], out[1]


def plain(results) -> list[dict]:
    return [r.model_dump() for r in results]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"samples": SAMPLES, "book": BOOK}


@app.post("/api/queue")
def queue(q: Queue):
    rows = []
    for k, s in SAMPLES.items():
        old, new = both(q.states.get(k) or State(approved=s["approved"], now=s["now"]))
        r = check(old, new, q.limits.model_dump(), plain(q.states[k].results) if k in q.states else [])
        rows.append({"id": k, **{f: r[f] for f in ("system", "owner", "verdict", "test_hours")}, "changes": len(r["changes"]),
                     "broken": len(r["findings"]), "open_tests": sum(t["state"] != "ok" for t in r["tests"])})
    return {"systems": rows}


@app.post("/api/check")
def check_one(ask: Ask):
    old, new = both(ask)
    text = ask.now
    for k, v in ask.volumes.items():
        if k not in new.parts or new.parts[k].per_week is None:
            raise DesignError(f"There is no part {k[:30]} with runs a week.")
        new.parts[k].per_week = v
        text = dump(new)
    return {**check(old, new, ask.limits.model_dump(), plain(ask.results)), "now": text}


@app.post("/api/approve")
def approve_one(ask: Ask):
    reasons, record = approve(*both(ask), ask.limits.model_dump(), plain(ask.results))
    if reasons:
        return JSONResponse({"error": "Not approved.", "reasons": reasons}, 409)
    return record


@app.post("/api/note")
async def read_note(n: Note):
    old, new = both(n)
    return await note.read(n.note, diff(old, new))


app.mount("/", StaticFiles(directory=WEB, html=True))

"""The page and its calls. Each visitor has a copy of the settings in memory; nothing is written to disk."""
import secrets
import threading
from collections import OrderedDict
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import changes, count, words
from .plan import GIVEN, make_plan
from .world import load_cases, load_requests, load_world

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 300
MAX_CHANGES = 40

app = FastAPI(title="Assistant team onboarding check")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_visitors: OrderedDict[str, changes.State] = OrderedDict()
_lock = threading.Lock()


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: str = Field(max_length=40)
    given: Literal["own_without", "own", "shared"]


def _state(request: Request, response: Response) -> changes.State:
    key = request.cookies.get("visitor", "")
    if key not in _visitors:
        if not (len(key) == 32 and key.isalnum()):
            key = secrets.token_hex(16)
        _visitors[key] = changes.State(load_world())
        while len(_visitors) > MAX_VISITORS:
            _visitors.popitem(last=False)
    _visitors.move_to_end(key)
    response.set_cookie("visitor", key, httponly=True, samesite="lax", max_age=86400)
    return _visitors[key]


def _asked(ask: Ask):
    found = next((r for r in load_requests() if r.id == ask.request), None)
    if found is None:
        raise HTTPException(404, "There is no such request.")
    return found


def _record(state: changes.State) -> dict:
    out = []
    for e in state.record:
        entry = asdict(e)
        del entry["ops"]
        entry["yaml"] = yaml.safe_dump(
            {"change": e.number, "asked_by": e.asked_by, "approved_by": e.approved_by, "at": e.at,
             "rules": e.rules, "steps": e.changes}, sort_keys=False, allow_unicode=True, width=100)
        out.append(entry)
    return {"record": out}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page(request: Request):
    response = FileResponse(STATIC / "index.html")
    with _lock:
        _state(request, response)
    return response


@app.get("/api/start")
def start():
    world = load_world()
    return {
        "requests": [{"id": r.id, "team": world.teams[r.team].name, "size": world.teams[r.team].size,
                      "text": " ".join(r.text.split())} for r in load_requests()],
        "given": [{"id": k, "name": v} for k, v in GIVEN.items()],
    }


@app.post("/api/plan")
def plan(ask: Ask, request: Request, response: Response):
    found = _asked(ask)
    with _lock:
        world = _state(request, response).world
        return words.show(world, found, make_plan(world, found, ask.given), ask.given)


@app.post("/api/switch-on")
def switch_on(ask: Ask, request: Request, response: Response):
    found = _asked(ask)
    with _lock:
        state = _state(request, response)
        result = make_plan(state.world, found, ask.given)
        if not result.ops:
            raise HTTPException(409, words.why_not(result))
        if len(state.record) >= MAX_CHANGES:
            raise HTTPException(409, "The record is full. Reset the sample data to go on.")
        changes.switch_on(state, result)
        return _record(state)


@app.post("/api/take-back/{number}")
def take_back(number: int, request: Request, response: Response):
    with _lock:
        state = _state(request, response)
        try:
            changes.take_back(state, number)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        except (RuntimeError, changes.Blocked) as e:
            raise HTTPException(409, str(e)) from e
        return _record(state)


@app.get("/api/record")
def record(request: Request, response: Response):
    with _lock:
        return _record(_state(request, response))


@app.post("/api/reset")
def reset(request: Request, response: Response):
    with _lock:
        state = _state(request, response)
        state.world, state.record = load_world(), []
        return _record(state)


@lru_cache
def _count():
    return count.count_cases(load_world(), load_cases())


@app.get("/api/count")
def counted():
    return _count()

from __future__ import annotations

import copy
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from opsdesk import core, data

FIELDS = ("key", "team", "title", "pain", "runs", "minutes", "share", "systems", "sensitive", "free_text", "decides")
MAX_ADDED = 20

app = FastAPI(title="Department automation desk")
lock = threading.Lock()
state: dict = {}


def reset() -> None:
    state.clear()
    state.update(requests=[dict(zip(FIELDS, row)) for row in data.SEED], pilots={}, rolled=set(), briefs={}, added=0)


reset()


class NewRequest(BaseModel):
    team: str
    title: str = Field(min_length=4, max_length=80)
    pain: str = Field(min_length=10, max_length=400)
    runs: int = Field(ge=1, le=2000)
    minutes: int = Field(ge=1, le=600)
    systems: int = Field(ge=0, le=6)
    sensitive: bool = False
    decides: bool = False


class Review(BaseModel):
    verdict: str = Field(pattern="^(approve|wrong)$")


def view() -> dict:
    with lock:
        rows = core.rank(state["requests"])
        for r in rows:
            r["has_tool"] = r["key"] in data.INBOX
            r["rolled_out"] = r["key"] in state["rolled"]
            r["brief"] = state["briefs"].get(r["key"])
        pilots = {k: {"items": v, **core.pilot(v)} for k, v in state["pilots"].items()}
        saved = sum(r["hours_month"] for r in rows if r["rolled_out"])
        return copy.deepcopy({"requests": rows, "pilots": pilots, "hours_saved": round(saved, 1)})


def find(key: str) -> dict:
    for r in state["requests"]:
        if r["key"] == key:
            return r
    raise HTTPException(404, "no such request")


def visitor(req: Request) -> str:
    return req.client.host if req.client else ""


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def get_state():
    return view()


@app.post("/api/reset")
def post_reset():
    with lock:
        reset()
    return view()


@app.post("/api/requests")
def add(body: NewRequest, req: Request):
    if body.team not in data.RATES:
        raise HTTPException(422, "unknown team")
    with lock:
        if state["added"] >= MAX_ADDED:
            raise HTTPException(429, "Too many requests added. Press Reset sample data.")
        state["added"] += 1
        key = f"new-{state['added']}"
        row = {"key": key, "share": 60, "free_text": True, **body.model_dump()}
        state["requests"].append(row)
    brief = core.brief(row, visitor(req))
    with lock:
        state["briefs"][key] = brief
    return {"key": key, **view()}


@app.post("/api/requests/{key}/brief")
def write_brief(key: str, req: Request):
    row = find(key)
    brief = core.brief(row, visitor(req))
    with lock:
        state["briefs"][key] = brief
    return view()


@app.post("/api/pilots/{key}/run")
def run(key: str, req: Request):
    find(key)
    if key not in data.INBOX:
        raise HTTPException(409, "This request has no tool yet.")
    items = core.run_tool(key, visitor(req))
    with lock:
        state["pilots"][key] = items
        state["rolled"].discard(key)
    return view()


@app.post("/api/pilots/{key}/items/{item}")
def review(key: str, item: str, body: Review):
    with lock:
        for i in state["pilots"].get(key, []):
            if i["id"] == item:
                i["review"] = body.verdict
                if body.verdict == "wrong":
                    state["rolled"].discard(key)
                break
        else:
            raise HTTPException(404, "no such item")
    return view()


@app.post("/api/pilots/{key}/rollout")
def rollout(key: str):
    with lock:
        status = core.pilot(state["pilots"].get(key, []))
        if not status["ready"]:
            raise HTTPException(409, status["note"])
        state["rolled"].add(key)
    return view()

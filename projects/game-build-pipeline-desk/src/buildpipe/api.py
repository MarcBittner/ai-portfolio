import threading
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .catalog import CAUSES, SITES, TITLES
from .pipeline import Build, Pipeline
from .schedule import plan

STATIC = Path(__file__).parent / "static"
MAX_SUBMITTED = 400

app = FastAPI(title="Game build pipeline desk")
lock = threading.Lock()
state = {"pipeline": Pipeline()}


class Change(BaseModel):
    title: str
    platforms: list[str]
    fault: str | None = None


class Send(BaseModel):
    site: str


def as_dict(build: Build) -> dict:
    return {**asdict(build), "minutes": build.minutes}


def snapshot() -> dict:
    p = state["pipeline"]
    recent = sorted(p.builds, key=lambda b: -b.id)[:12]
    return {
        "titles": TITLES, "sites": SITES,
        "faults": {k: {"name": c["name"], "platforms": c["platforms"]} for k, c in CAUSES.items()},
        "failures": p.failures(), "health": p.health(), "recent": [as_dict(b) for b in recent],
        "guards": sorted(p.guards),
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def get_state():
    with lock:
        return snapshot()


@app.post("/api/changes")
def submit(change: Change):
    with lock:
        if change.title not in TITLES or (change.fault and change.fault not in CAUSES):
            raise HTTPException(422, "Unknown title or fault.")
        if len(state["pipeline"].builds) > MAX_SUBMITTED:
            state["pipeline"] = Pipeline()
        try:
            made = state["pipeline"].submit(change.title, change.platforms, change.fault)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return {"builds": [as_dict(b) for b in made]}


@app.post("/api/builds/{build_id}/send")
def send(build_id: int, body: Send):
    with lock:
        try:
            return as_dict(state["pipeline"].distribute(build_id, body.site))
        except KeyError as e:
            raise HTTPException(404, "No such build or site.") from e
        except ValueError as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/guards/{key}")
def add_guard(key: str):
    if key not in CAUSES:
        raise HTTPException(404, "No such cause.")
    with lock:
        state["pipeline"].guards.add(key)
        return snapshot()


@app.get("/api/postmortem/{key}", response_class=PlainTextResponse)
def postmortem(key: str):
    with lock:
        try:
            return state["pipeline"].postmortem(key)
        except KeyError as e:
            raise HTTPException(404, "No failures of that kind.") from e


@app.get("/api/jenkinsfile", response_class=PlainTextResponse)
def jenkinsfile():
    with lock:
        return state["pipeline"].jenkinsfile()


@app.get("/api/plan")
def get_plan(build_agents: int = Query(4, ge=1, le=12), mac_agents: int = Query(1, ge=1, le=4),
             cache: bool = False, incremental: bool = False):
    return {"now": plan(build_agents, mac_agents, cache, incremental), "today": plan(4, 1, False, False)}


@app.post("/api/reset")
def reset():
    with lock:
        state["pipeline"] = Pipeline()
        return snapshot()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")

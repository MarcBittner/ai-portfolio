from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import access, gate, llm
from .feeds import FEEDS
from .pipeline import FAULTS, Lake
from .plans import SAMPLES

HERE = Path(__file__).parent
CAUSES = {
    "throttled": "Likely cause: too many transform runs at once. Check the job's concurrency limit and stagger the schedules.",
    "expired_secret": "Likely cause: the source credential passed its expiry. Check the rotation schedule and rotate before expiry.",
    "bad_rows": "Likely cause: a data entry or export error at the source. Compare the quarantined rows with the source record.",
    "new_column": "Likely cause: the source shipped a new field. Confirm its meaning and add it to the data contract.",
    "renamed_column": "Likely cause: the source renamed a field. Ask the owner to confirm, and to announce renames in advance.",
    "late": "Likely cause: the source export did not run or could not upload. Check the source job and alert on missing objects.",
}
app = FastAPI(title="Emergency data lake desk")
_lakes: OrderedDict[str, Lake] = OrderedDict()
_lock = threading.Lock()
MAX_VISITORS = 100


def _lake(visitor: str) -> Lake:
    key = visitor[:64] or "anonymous"
    with _lock:
        if key not in _lakes:
            _lakes[key] = Lake()
            while len(_lakes) > MAX_VISITORS:
                _lakes.popitem(last=False)
        _lakes.move_to_end(key)
        return _lakes[key]


class Run(BaseModel):
    feed: str = "hospital_beds"
    fault: str = "none"


class Query(BaseModel):
    role: str
    feed: str
    columns: list[str] = Field(default_factory=list, max_length=20)
    latest_only: bool = False


class Ref(BaseModel):
    id: str = Field(max_length=80)


def _module_source() -> str:
    for base in (HERE.parents[1], Path("/app")):
        path = base / "infra" / "modules" / "lake_zone" / "main.tf"
        if path.exists():
            return path.read_text()
    return ""


def _state(lake: Lake) -> dict:
    return {"clock_min": lake.clock, "batch": lake.batch, "feeds": lake.status(), "incidents": lake.incidents}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/meta")
def meta():
    return {"visitor": uuid.uuid4().hex, "faults": FAULTS, "feeds": {f: m["title"] for f, m in FEEDS.items()},
            "roles": {k: v["title"] for k, v in access.ROLES.items()},
            "plans": {k: v["title"] for k, v in SAMPLES.items()}, "module": _module_source()}


@app.get("/api/state")
def state(x_visitor: str = Header("")):
    return _state(_lake(x_visitor))


@app.post("/api/run")
def run(body: Run, x_visitor: str = Header("")):
    lake = _lake(x_visitor)
    try:
        lake.run(body.feed, body.fault)
    except KeyError as e:
        raise HTTPException(422, "unknown feed or fault") from e
    return _state(lake)


@app.post("/api/approve/{feed}")
def approve(feed: str, x_visitor: str = Header("")):
    lake = _lake(x_visitor)
    try:
        lake.approve_mapping(feed)
    except KeyError as e:
        raise HTTPException(409, "nothing is held for this feed") from e
    return _state(lake)


@app.post("/api/reset")
def reset(x_visitor: str = Header("")):
    with _lock:
        _lakes.pop(x_visitor[:64] or "anonymous", None)
    return _state(_lake(x_visitor))


@app.post("/api/explain")
def explain(body: Ref, x_visitor: str = Header("")):
    incident = next((i for i in _lake(x_visitor).incidents if i["id"] == body.id), None)
    if not incident:
        raise HTTPException(404, "that incident is no longer listed")
    log = "\n".join(incident["log"])
    fallback = f"{CAUSES[incident['fault']]} Next: {incident['next']}"
    system = ("You help an on-call engineer on an emergency-management data lake. Using only the log and the decision given, "
              "say the likely cause, how to confirm it, and how to stop it recurring. Three short plain sentences. "
              "Do not change the decision or invent numbers.")
    return llm.chat(system, f"Log:\n{log}\nDecision already taken: {incident['action']} {incident['next']}",
                    fallback, visitor=x_visitor[:64])


@app.post("/api/query")
def run_query(body: Query, x_visitor: str = Header("")):
    if body.role not in access.ROLES or body.feed not in FEEDS:
        raise HTTPException(422, "unknown role or table")
    try:
        return access.query(_lake(x_visitor), body.role, body.feed, body.columns, body.latest_only)
    except access.Denied as e:
        raise HTTPException(403, str(e)) from e


@app.get("/api/plan/{name}")
def plan(name: str):
    if name not in SAMPLES:
        raise HTTPException(404, "unknown plan")
    sample = SAMPLES[name]["plan"]
    return {"plan": sample, "findings": gate.check(sample)}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(x_visitor: str = Header("")):
    return _lake(x_visitor).metrics()

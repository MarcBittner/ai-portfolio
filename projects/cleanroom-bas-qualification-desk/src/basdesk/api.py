from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from .diagnose import diagnose
from .plant import FAULTS, POINTS, simulate
from .qualify import fingerprint
from .store import CHANGES, Refused, Store

app = FastAPI(title="cleanroom-bas-qualification-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, Store] = OrderedDict()
MAX_SESSIONS = 200


def _store(req: Request) -> Store:
    key = req.headers.get("x-session", "anonymous")[:64]
    store = SESSIONS.pop(key, None) or Store()
    SESSIONS[key] = store
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    return store


def _state(store: Store) -> dict:
    return {
        "config": fingerprint(store.running),
        "open_change": CHANGES[store.change][0] if store.change else None,
        "results": store.results,
        "trace": store.trace(),
        "audit": store.audit[-12:],
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/state")
def state(req: Request) -> dict:
    return _state(_store(req))


@app.get("/api/meta")
def meta() -> dict:
    return {
        "faults": {k: f.title for k, f in FAULTS.items()},
        "changes": {k: v[0] for k, v in CHANGES.items()},
        "points": [{"id": p[0], "name": p[1], "units": p[2], "type": p[3], "key": p[4]} for p in POINTS],
    }


@app.post("/api/trend")
def trend(req: Request, fault: str | None = None) -> dict:
    if fault and fault not in FAULTS:
        raise HTTPException(404, "unknown fault")
    store = _store(req)
    run = simulate(store.running, fault=fault or None)
    if fault:
        store.log("fault simulated", FAULTS[fault].title)
    return {
        "samples": [asdict(s) for s in run.samples],
        "alarms": [asdict(a) for a in run.alarms],
        "diagnosis": diagnose(store.running, run) if fault else [],
        "low_limit": store.running.pressure_low,
    }


@app.post("/api/qualify")
def qualify(req: Request) -> dict:
    store = _store(req)
    store.qualify()
    return _state(store)


@app.post("/api/change/{key}")
def change(req: Request, key: str) -> dict:
    if key not in CHANGES:
        raise HTTPException(404, "unknown change")
    store = _store(req)
    store.propose(key)
    return _state(store)


@app.post("/api/{action}")
def decide(req: Request, action: str) -> dict:
    if action not in ("release", "reject"):
        raise HTTPException(404, "unknown action")
    store = _store(req)
    try:
        getattr(store, action)()
    except Refused as ex:
        raise HTTPException(409, str(ex)) from ex
    return _state(store)

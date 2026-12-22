import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import engine
from .connectors import CONNECTORS
from .data import ALERTS, BY_ID, CLASSES

app = FastAPI(title="Alert investigation gap desk")
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()
# One shared state for all visitors; "Reset demo" restores it.
_state = {"live": set(), "approved": set()}


class Candidate(BaseModel):
    changes: list[str] = []


def _checked(changes: list[str]) -> set[str]:
    unknown = set(changes) - set(engine.CHANGES)
    if unknown:
        raise HTTPException(422, f"Unknown change: {', '.join(sorted(unknown))}")
    return set(changes)


@app.get("/health")
def health():
    return {"ok": True, "alerts": len(ALERTS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    with _lock:
        live = set(_state["live"])
    tools = engine.tools_of(live)
    return {"live": sorted(live), "classes": CLASSES, **engine.replay(live), "weaknesses": engine.weaknesses(live),
            "tools": [{"name": c.name, "kind": c.kind, "connected": k in tools} for k, c in CONNECTORS.items()]}


@app.get("/api/alerts/{alert_id}")
def alert(alert_id: str):
    a = BY_ID.get(alert_id)
    if not a:
        raise HTTPException(404, "No such alert")
    with _lock:
        live, approved = set(_state["live"]), alert_id in _state["approved"]
    r = engine.investigate(a, live)
    return {**r, "title": a["title"], "subject": a["subject"], "entity": a["entity"], "truth": a["truth"], "note": a["note"],
            "grade": engine.grade(a, r["verdict"]), "approved": approved}


@app.post("/api/alerts/{alert_id}/approve")
def approve(alert_id: str):
    a = BY_ID.get(alert_id)
    if not a:
        raise HTTPException(404, "No such alert")
    with _lock:
        if not engine.investigate(a, _state["live"])["response"]:
            raise HTTPException(409, "The investigation proposes no response for this alert")
        _state["approved"].add(alert_id)
    return {"approved": True}


@app.post("/api/replay")
def replay(c: Candidate):
    wanted = _checked(c.changes)
    with _lock:
        live = set(_state["live"])
    return engine.compare(live, live | wanted)


@app.post("/api/ship")
def ship(c: Candidate):
    wanted = _checked(c.changes)
    with _lock:
        result = engine.compare(_state["live"], _state["live"] | wanted)
        if not result["can_ship"]:
            raise HTTPException(409, "Blocked: " + (" ".join(result["blocked_because"]) or "nothing to ship"))
        _state["live"] |= wanted
    return {"live": sorted(_state["live"])}


@app.post("/api/reset")
def reset():
    with _lock:
        _state["live"].clear()
        _state["approved"].clear()
    return {"ok": True}

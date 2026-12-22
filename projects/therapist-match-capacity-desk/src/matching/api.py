from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from .models import CANDIDATES
from .service import Desk

app = FastAPI(title="therapist-match-capacity-desk")
desk = Desk()
SLOTS = Query(1.0, ge=0.25, le=2.0)


@app.get("/health")
def health():
    return {"status": "ok", "live_model": desk.registry.live_key}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/plan")
def plan(slot_factor: float = SLOTS):
    return desk.plan(slot_factor)


@app.get("/api/members/{member_id}")
def member(member_id: int):
    out = desk.explain(member_id)
    if out is None:
        raise HTTPException(404, "no such member in the queue")
    return out


@app.post("/api/simulate")
def simulate(slot_factor: float = SLOTS):
    return desk.simulate(slot_factor)


@app.get("/api/models")
def registry():
    return desk.registry_view()


@app.post("/api/models/{key}")
def submit(key: str):
    if key not in CANDIDATES:
        raise HTTPException(404, "no such candidate")
    return desk.submit(key)


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}

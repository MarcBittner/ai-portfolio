from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from drivedata.store import BY_ID, CLIPS, TRAIN, Store

app = FastAPI(title="drive-data-lineage-search")
store = Store()
INDEX = Path(__file__).parent / "static" / "index.html"


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    k: int = Field(default=12, ge=1, le=50)
    weather: str | None = None
    time: str | None = None
    road: str | None = None


class Curate(BaseModel):
    clip_ids: list[str] = Field(min_length=1, max_length=50)
    note: str = Field(default="mined events", max_length=200)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok", "clips": len(CLIPS)}


@app.post("/search")
def search(body: Search):
    return {"hits": store.search(body.query, body.k, weather=body.weather, time=body.time, road=body.road)}


@app.post("/curate")
def curate(body: Curate):
    unknown = [i for i in body.clip_ids if i not in BY_ID]
    if unknown:
        raise HTTPException(422, f"unknown clips: {unknown[:3]}")
    with store.lock:
        # Caps the table history a public visitor can pile up.
        if len(store.history[TRAIN]) >= 20:
            store.reset()
        before = store.history[TRAIN][-1]["version"]
        entry = store.commit(TRAIN, body.clip_ids, body.note, append=True)
        return {"version": entry, "diff": store.diff(TRAIN, before, entry["version"])}


@app.get("/state")
def state():
    return store.state()


@app.get("/lineage")
def lineage(batch: str = "batch-07"):
    return store.impact(batch)


@app.post("/rebuild")
def rebuild():
    with store.lock:
        if len(store.history[TRAIN]) >= 20:
            store.reset()
        model = store.rebuild()
        return {"model": model, "gates": store.gates()}


@app.post("/reset")
def reset():
    store.reset()
    return {"status": "reset"}

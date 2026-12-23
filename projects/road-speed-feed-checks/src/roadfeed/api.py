import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, pipeline, storage

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Road speed feed checks")


class RunRequest(BaseModel):
    fixes: dict[str, str] = Field(default_factory=dict, max_length=9)


class QueryRequest(BaseModel):
    segment_id: str
    hour: int


@lru_cache(maxsize=1)
def raw():
    return data.raw_pings()


@lru_cache(maxsize=64)
def _run(fixes: tuple) -> dict:
    return pipeline.run(raw(), dict(fixes))


def run_checked(fixes: dict[str, str]) -> dict:
    known = {data.batch_id(f, h) for f in data.FEEDS for h in data.HOURS}
    if not set(fixes) <= known or not set(fixes.values()) <= set(pipeline.FIXES):
        raise HTTPException(422, "unknown batch or fix")
    return _run(tuple(sorted(fixes.items())))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/segments.geojson")
def segments():
    return data.segments_geojson()


@app.get("/api/fixes")
def fixes():
    return pipeline.FIXES


@app.post("/api/run")
def run(req: RunRequest):
    return run_checked(req.fixes)


@app.get("/api/speeds.geojson")
def speeds(slot: str = "08:00", fix: str = ""):
    """fix is a comma list such as phone-08:local_time,car-07:kmh."""
    chosen = dict(p.split(":", 1) for p in fix.split(",") if ":" in p)
    cells = {c["segment_id"]: c for c in run_checked(chosen)["cells"] if c["slot"] == slot}
    if not cells:
        raise HTTPException(422, "slot must be a quarter hour from 07:00 to 09:45")
    doc = data.segments_geojson()
    for f in doc["features"]:
        c = cells[f["properties"]["id"]]
        f["properties"].update(slot=slot, mph=c["mph"], vehicles=c["vehicles"], state=c["state"])
    return doc


@app.post("/api/query")
def query(req: QueryRequest):
    if req.segment_id not in {s[0] for s in data.SEGMENTS} or req.hour not in data.HOURS:
        raise HTTPException(422, "unknown segment or hour")
    return storage.query(req.segment_id, req.hour)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .catalog import FLOWS, SAMPLES
from .engine import Console, Run

app = FastAPI(title="iPaaS flow console")
console = Console()
STATIC = Path(__file__).parent / "static"


class LookupEdit(BaseModel):
    table: str
    key: str
    value: str


class RunRequest(BaseModel):
    flow: str
    payload: dict[str, Any]


class Toggle(BaseModel):
    on: bool


def _run(r: Run) -> dict:
    return {
        "id": r.id, "flow": r.flow, "trigger": r.trigger, "status": r.status, "at": r.at, "payload": r.payload,
        "output": r.output, "wire": r.wire, "error": r.error, "steps": r.steps, "retry_of": r.retry_of,
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview() -> dict:
    return {
        "flows": {k: {kk: v[kk] for kk in ("name", "trigger", "source", "target", "target_protocol", "mappings")} for k, v in FLOWS.items()},
        "lookups": console.lookups,
        "health": console.health(),
        "samples": {k: {"flow": s["flow"], "label": s["label"]} for k, s in SAMPLES.items()},
    }


@app.get("/api/samples/{key}")
def sample(key: str) -> dict:
    if key not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    return {"flow": SAMPLES[key]["flow"], "payload": console.sample(key)["payload"]}


@app.post("/api/runs")
def run(req: RunRequest) -> dict:
    if req.flow not in FLOWS:
        raise HTTPException(404, "unknown flow")
    return _run(console.run(req.flow, req.payload))


@app.get("/api/runs")
def runs() -> list[dict]:
    return [_run(r) for r in reversed(console.runs)]


@app.post("/api/runs/{run_id}/retry")
def retry(run_id: int) -> dict:
    try:
        return _run(console.retry(run_id))
    except StopIteration:
        raise HTTPException(404, "unknown run") from None


@app.put("/api/lookups")
def edit_lookup(edit: LookupEdit) -> dict:
    try:
        console.set_lookup(edit.table, edit.key.strip(), edit.value.strip())
    except KeyError:
        raise HTTPException(404, "unknown lookup table") from None
    return {"table": edit.table, "entries": console.lookups[edit.table]}


@app.put("/api/flows/{flow_id}/enabled")
def toggle(flow_id: str, t: Toggle) -> dict:
    if flow_id not in FLOWS:
        raise HTTPException(404, "unknown flow")
    console.flow_on[flow_id] = t.on
    return console.health()[flow_id]


@app.post("/api/reset")
def reset() -> dict:
    console.reset()
    return {"ok": True}

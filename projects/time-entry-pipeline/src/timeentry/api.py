from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import describe as desc
from .data import GUIDED_SEED, MATTERS, Event, events_json, generate_day
from .evaluate import GATE, evaluate, gate
from .llm import gateway_url
from .pipeline import attribute, run

app = FastAPI(title="time-entry-pipeline")
STATIC = Path(__file__).parent / "static"


class DayRequest(BaseModel):
    seed: int = Field(GUIDED_SEED, ge=1, le=9999)
    overrides: dict[str, str] = {}


class DescribeRequest(DayRequest):
    entry_id: str


class ProposeRequest(DayRequest):
    event_id: str


def visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@lru_cache(maxsize=256)
def day(seed: int) -> tuple[Event, ...]:
    return tuple(generate_day(seed))


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": bool(gateway_url())}


@app.get("/api/matters")
def matters() -> dict:
    return {k: v["name"] for k, v in MATTERS.items()}


@app.post("/api/events")
def events(r: DayRequest) -> dict:
    return {"seed": r.seed, "events": events_json(list(day(r.seed)))}


@app.post("/api/run")
def run_day(r: DayRequest) -> dict:
    return run(list(day(r.seed)), r.overrides)


@app.post("/api/describe")
def describe_entry(r: DescribeRequest, req: Request) -> dict:
    evs = list(day(r.seed))
    result = run(evs, r.overrides)
    entry = next((e for e in result["entries"] if e["id"] == r.entry_id), None)
    if not entry:
        raise HTTPException(404, "no such entry")
    chosen = [e for e in evs if e.id in entry["event_ids"]]
    return {"entry_id": r.entry_id, **desc.describe(entry["matter"], chosen, visitor(req))}


@app.post("/api/propose")
def propose(r: ProposeRequest, req: Request) -> dict:
    evs = list(day(r.seed))
    idx = next((i for i, e in enumerate(evs) if e.id == r.event_id), None)
    if idx is None:
        raise HTTPException(404, "no such event")
    a = attribute(evs)[idx]
    near = [evs[j] for j in (idx - 1, idx + 1) if 0 <= j < len(evs)]
    return {"event_id": r.event_id, "candidates": a.candidates,
            **desc.propose_matter(evs[idx], near, a.candidates, visitor(req))}


@lru_cache(maxsize=1)
def _eval() -> dict:
    r = evaluate()
    return {"result": r, "gate": GATE, "failed": gate(r)}


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, data
from .audit import AuditLog
from .models import FRICTION, LOSS, METHODS, Lab

app = FastAPI(title="Identity abuse decision desk")
db = data.build()
lab = Lab(db)
log = AuditLog()
lock = Lock()
STATIC = Path(__file__).parent / "static"

Kind = Query("sms", pattern="^(sms|login|signup)$")
Cost = Query(None, ge=0, le=1000)


class Ask(BaseModel):
    event_id: int = Field(ge=1)


class Record(Ask):
    action: str = Field(pattern="^(allow|step up|block)$")
    reason: str = Field(min_length=3, max_length=200)


def cost(kind: str, value: float | None) -> float:
    return FRICTION[kind] if value is None else value


@lru_cache(maxsize=64)
def comparison(kind: str, fp_cost: float) -> dict:
    return lab.compare(kind, fp_cost)


@lru_cache(maxsize=64)
def block_line(kind: str) -> float:
    return lab.best_threshold(lab.scores["model"], kind, FRICTION[kind])


def event_or_404(event_id: int) -> dict:
    if event_id > len(lab.rows):
        raise HTTPException(404, "no such request")
    return lab.rows[event_id - 1]


def view(event: dict) -> dict:
    i = event["id"] - 1
    score, line = float(lab.scores["model"][i]), block_line(event["kind"])
    keys = ("id", "kind", "actor", "delegation", "region", "account", "story", "day")
    return {
        **{k: event[k] for k in keys}, "score": round(score, 3), "block_line": line,
        "action": agent.decide(score, line, event),
        "bot_check": "block" if lab.scores["bot"][i] >= 0.5 else "allow",
        "reasons": lab.contributions(i),
    }


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "events": len(lab.rows)}


@app.get("/api/compare")
def compare(kind: str = Kind, fp_cost: float | None = Cost):
    return {**comparison(kind, cost(kind, fp_cost)), "loss_per_miss": LOSS[kind]}


@app.get("/api/curve")
def curve(kind: str = Kind, method: str = Query("model"), fp_cost: float | None = Cost):
    if method not in METHODS:
        raise HTTPException(422, "unknown method")
    return lab.curve(kind, method, cost(kind, fp_cost))


@app.get("/api/honesty")
def honesty(kind: str = Kind, fp_cost: float | None = Cost):
    return lab.honesty(kind, cost(kind, fp_cost))


@app.get("/api/queue")
def queue():
    stories = [r for r in lab.rows if r["story"]]
    borderline = []
    for kind in data.KINDS:
        line = block_line(kind)
        near = [r for r in lab.rows if r["kind"] == kind and r["day"] >= data.DAYS - 3 and not r["story"]
                and line / 2 <= lab.scores["model"][r["id"] - 1]]
        borderline += sorted(near, key=lambda r: abs(float(lab.scores["model"][r["id"] - 1]) - line))[:3]
    return [view(r) for r in stories + borderline]


@app.post("/api/investigate")
def investigate(body: Ask, request: Request):
    event = event_or_404(body.event_id)
    visitor = (request.headers.get("x-forwarded-for") or "anon").split(",")[0].strip()[:64]
    with lock:
        steps = agent.gather(db, event)
    line = block_line(event["kind"])
    result = agent.investigate(_Snapshot(steps), lab, body.event_id, line, visitor)
    return result


class _Snapshot:
    """Replays rows already read under the lock, so the model call does not hold the database."""

    def __init__(self, steps):
        self.rows = iter(s["result"] for s in steps)

    def execute(self, *_):
        row = next(self.rows)
        return type("R", (), {"fetchone": lambda _self: row})()


@app.post("/api/decisions")
def record(body: Record):
    event = event_or_404(body.event_id)
    v = view(event)
    with lock:
        return log.add(event_id=body.event_id, kind=event["kind"], policy=v["action"], action=body.action,
                       score=v["score"], block_line=v["block_line"], reason=body.reason, reasons=v["reasons"])


@app.get("/api/audit")
def audit():
    with lock:
        return {"intact": log.verify(), "entries": log.entries[-20:]}

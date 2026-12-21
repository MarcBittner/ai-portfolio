from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gateway, orchestrate
from .cloud import CLOUDS, compare

app = FastAPI(title="clinical-event-integration-gateway", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class RunReq(BaseModel):
    mode: str = "flaky"
    events: int = Field(12, ge=1, le=40)
    duplicates: int = Field(2, ge=0, le=10)
    forged: int = Field(1, ge=0, le=5)
    breaker: bool = True
    idempotent: bool = True
    idem_key: bool = False


class PlanReq(BaseModel):
    events_per_sec: float = Field(50, gt=0, le=5000)
    p95_budget_ms: int = Field(500, ge=50, le=5000)
    phi: bool = True
    regions: int = Field(1, ge=1, le=3)


class MsgReq(BaseModel):
    message: str = Field(max_length=500)
    version: str = "v2"
    use_model: bool = False


def _run(r: RunReq) -> tuple[list[dict], gateway.Result]:
    if r.mode not in gateway.MODES:
        raise HTTPException(422, f"mode must be one of {sorted(gateway.MODES)}")
    ev = gateway.make_events(r.events, r.duplicates, r.forged)
    return ev, gateway.run(ev, r.mode, r.breaker, r.idempotent, r.idem_key)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/modes")
def modes() -> dict:
    return {"modes": gateway.MODES, "clouds": list(CLOUDS), "versions": list(orchestrate.PROMPTS), "samples": [c[0] for c in orchestrate.CASES]}


@app.post("/api/run")
def run(r: RunReq) -> dict:
    ev, res = _run(r)
    return {"summary": res.summary(len(ev)), "traces": [t.dict() for t in res.traces], "dead": res.dead, "rejected": res.rejected}


@app.websocket("/ws/run")
async def ws_run(ws: WebSocket) -> None:
    await ws.accept()
    try:
        r = RunReq(**(await ws.receive_json()))
        ev, res = _run(r)
    except (ValueError, HTTPException) as e:
        await ws.send_json({"type": "error", "detail": str(e)})
        await ws.close()
        return
    for t in res.traces:
        await ws.send_json({"type": "trace", **t.dict()})
        await asyncio.sleep(0.02)
    await ws.send_json({"type": "summary", **res.summary(len(ev))})
    await ws.close()


@app.post("/api/plan")
def plan(p: PlanReq) -> dict:
    return {"options": compare(p.events_per_sec, p.p95_budget_ms, p.phi, p.regions)}


@app.get("/api/eval")
def evaluation() -> dict:
    return orchestrate.evaluate()


@app.post("/api/message")
def message(m: MsgReq, req: Request) -> dict:
    if m.version not in orchestrate.PROMPTS:
        raise HTTPException(422, "unknown prompt version")
    fwd = req.headers.get("x-forwarded-for", "")
    return orchestrate.handle(m.version, m.message, m.use_model, fwd.split(",")[0].strip())


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

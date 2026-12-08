from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import agent, llm
from .data import CHANNELS, SCRIPT, VERSIONS
from .evaluate import THRESHOLDS, evaluate, gate
from .sim import simulate
from .world import World

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000
MAX_SESSIONS = 40
SID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")

app = FastAPI(title="conversation-agent-runtime-lab", docs_url=None, redoc_url=None)
WORLDS: OrderedDict[str, World] = OrderedDict()
SIMS: dict[tuple, dict] = {}


class TurnIn(BaseModel):
    channel: str
    text: str
    policy: str = "v1"


class SimIn(BaseModel):
    workers: int = 8
    shed: bool = False
    version: str = "v1"


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _world(request: Request, reset: bool = False) -> World:
    sid = request.headers.get("x-session", "")
    if not SID.match(sid):
        raise HTTPException(400, "x-session header required (6-64 chars)")
    if reset or sid not in WORLDS:
        WORLDS[sid] = World()
        while len(WORLDS) > MAX_SESSIONS:
            WORLDS.popitem(last=False)
    WORLDS.move_to_end(sid)
    return WORLDS[sid]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/meta")
def meta() -> dict:
    return {"channels": CHANNELS, "script": SCRIPT, "versions": VERSIONS, "model_available": llm.enabled(), "thresholds": THRESHOLDS}


@app.post("/api/reset")
def reset(request: Request) -> dict:
    return _world(request, reset=True).snapshot()


@app.get("/api/state")
def state(request: Request) -> dict:
    return _world(request).snapshot()


@app.post("/api/turn")
def turn(body: TurnIn, request: Request) -> dict:
    if body.channel not in CHANNELS or body.policy not in ("v1", "v2", "model"):
        raise HTTPException(422, "unknown channel or policy")
    text = body.text.strip()
    if not text or len(text) > 500:
        raise HTTPException(422, "message must be 1-500 characters")
    world = _world(request)
    t = agent.run_turn(world, body.channel, text, body.policy, _visitor(request))
    return {"reply": t.reply, "intent": t.intent, "tool": t.tool, "outcome": t.outcome, "spans": t.spans, "tier": t.tier,
            "label": t.label, "notes": t.notes, "tokens_in": t.tokens_in, "cost": round(t.cost, 6), "state": world.snapshot(),
            "budget_ms": CHANNELS[body.channel]["budget_ms"]}


@app.post("/api/simulate")
def sim(body: SimIn) -> dict:
    if not 1 <= body.workers <= 64 or body.version not in VERSIONS:
        raise HTTPException(422, "workers 1-64, version v1|v2")
    key = (body.workers, body.shed, body.version)
    if key not in SIMS:
        SIMS[key] = simulate(body.workers, body.shed, body.version)
    return SIMS[key]


@app.get("/api/eval")
def eval_(policy: str = "v1") -> dict:
    if policy not in VERSIONS:
        raise HTTPException(422, "policy v1|v2")
    return evaluate(policy)


@app.get("/api/gate")
def gate_(version: str = "v1") -> dict:
    if version not in VERSIONS:
        raise HTTPException(422, "version v1|v2")
    return gate(version)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

import secrets
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Body, Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import evaluate, runtime, tools
from .policy import LANES

app = FastAPI(title="care-platform-agent-front-door")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 500

# Synthetic 30-day history: team, agent tasks attempted, finished without a person, spend in USD, model calls.
HISTORY = [("Care Platform Engineering", 1480, 1102, 114.0, 21900), ("Clinical Care Support", 920, 598, 31.2, 4100), ("Analytics", 2100, 336, 20.0, 38800)]


def session(response: Response, sid: str | None = Cookie(default=None)) -> dict:
    if sid not in SESSIONS:
        sid = secrets.token_hex(12)
        SESSIONS[sid] = {"id": sid, "down": set(), "spent": {}, "traces": []}
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


Session = Annotated[dict, Depends(session)]


class Run(BaseModel):
    agent: str = "care-agent"
    request: str = Field(min_length=3, max_length=300)
    use_model: bool = False


class Outage(BaseModel):
    lane: str
    down: bool


class Proposal(BaseModel):
    name: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/platform")
def platform(s: Session) -> dict:
    return {"agents": {n: {**a, "spent": s["spent"].get(n, a["spent"])} for n, a in tools.AGENTS.items()},
            "lanes": {n: {"provider": v.provider, "usd_per_1k": v.usd_per_1k, "latency_ms": v.latency_ms, "down": n in s["down"]}
                      for n, v in LANES.items()},
            "proposals": evaluate.PROPOSALS}


@app.post("/api/run")
def run(body: Run, request: Request, s: Session) -> dict:
    if body.agent not in tools.AGENTS:
        raise HTTPException(404, "unknown agent")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or s["id"]
    return runtime.run(body.agent, body.request, s, body.use_model, visitor)


@app.post("/api/outage")
def outage(body: Outage, s: Session) -> dict:
    if body.lane not in LANES:
        raise HTTPException(404, "unknown lane")
    (s["down"].add if body.down else s["down"].discard)(body.lane)
    return {"down": sorted(s["down"])}


@app.post("/api/gate")
def gate(body: Proposal) -> dict:
    if body.name not in evaluate.PROPOSALS:
        raise HTTPException(404, "unknown proposal")
    report = evaluate.run(evaluate.candidate(body.name))
    return {**report, "decision_record": evaluate.decision_record(body.name, report)}


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.get("/api/outcomes")
def outcomes(s: Session) -> dict:
    rows = [{"team": t, "tasks": n, "finished": ok, "success": round(ok / n, 3), "spend_usd": usd,
             "usd_per_finished": round(usd / ok, 3), "model_calls": calls} for t, n, ok, usd, calls in HISTORY]
    return {"history": rows, "traces": s["traces"][::-1]}


@app.post("/mcp")
def mcp_endpoint(message: Annotated[dict, Body()], authorization: Annotated[str, Header()] = ""):
    agent = tools.agent_for(authorization)
    if agent is None:
        raise HTTPException(401, "send Authorization: Bearer demo-<agent name>")
    reply = tools.mcp(agent, message)
    return Response(status_code=202) if reply is None else reply

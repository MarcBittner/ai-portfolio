import json
import secrets
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from factory import loop, mcp, quarter, rules, world

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
SESSIONS: OrderedDict = OrderedDict()
LOCK = Lock()
app = FastAPI(title="Clinic notes factory desk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def blank():
    return {"state": mcp.new_state(), "run": None, "quarter": None, "lock": Lock()}


def open_session():
    sid = secrets.token_urlsafe(18)
    with LOCK:
        SESSIONS[sid] = blank()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return sid


def session(sid):
    with LOCK:
        if sid not in SESSIONS:
            raise HTTPException(404, "This visit has expired. Press Reset to start again.")
        SESSIONS.move_to_end(sid)
        return SESSIONS[sid]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session: str = Field(max_length=64)


class Run(Body):
    proposal: Literal["more-workers", "bigger-workers", "new-release", "open-bucket", "quiet-alarm", "debug-logs"]
    max_steps: int = Field(ge=1, le=30)
    max_cents: int = Field(ge=1, le=20)


class Decision(Body):
    name: str = Field(min_length=1, max_length=40)
    decision: Literal["approve", "decline"]
    share: Literal[5, 10, 25]


class Weights(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reliability: int = Field(ge=0, le=5)
    cost: int = Field(ge=0, le=5)
    hours: int = Field(ge=0, le=5)


class Quarter(Body):
    weights: Weights
    team: int = Field(ge=2, le=5)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


def view(run, state):
    checks = state["checks"]
    return {**run, "tests": state["tests"], "checks": checks, "plan": state["plan"], "diff": world.diff(state["proposal"]) if state["proposal"] else None, "approval": state["approval"], "canary": state["canary"]}


@app.post("/api/session")
def new_session():
    return {
        "session": open_session(),
        "proposals": {k: {"title": v["title"], "why": v["why"]} for k, v in world.PROPOSALS.items()},
        "tools": mcp.handle(mcp.new_state(), {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}),
        "rules": [{"rule": r[0], "title": r[1], "reason": r[2], "mapping": r[4]} for r in rules.RULES],
        "raw_log": world.RAW_LOG,
        "candidates": quarter.CANDIDATES,
        "prices": {"in": loop.PRICE_IN, "out": loop.PRICE_OUT},
        "public_sources": {"criteria_text": rules.TSC, "criteria_official": rules.AICPA},
    }


@app.post("/api/run")
def run_loop(body: Run):
    s = session(body.session)
    with s["lock"]:
        s["run"] = loop.start(s["state"], body.proposal, body.max_steps, body.max_cents)
        return view(s["run"], s["state"])


@app.post("/api/approve")
def approve(body: Decision):
    s = session(body.session)
    name = body.name.strip()
    with s["lock"]:
        if not s["run"] or s["run"]["status"] != "waiting for a person":
            raise HTTPException(409, "Nothing is waiting for a person.")
        if not name:
            raise HTTPException(422, "name: type a name")
        s["run"] = loop.decide(s["run"], s["state"], name, body.decision, body.share)
        return view(s["run"], s["state"])


@app.post("/api/quarter")
def plan_quarter(body: Quarter):
    s = session(body.session)
    with s["lock"]:
        s["quarter"] = quarter.plan(body.weights.model_dump(), body.team)
        return s["quarter"]


@app.get("/api/evidence")
def evidence(session_id: str):
    s = session(session_id)
    with s["lock"]:
        run, state = s["run"], s["state"]
        if not run:
            raise HTTPException(409, "Run the loop first.")
        calls = run["calls"]
        data = {
            "note": "Made-up data. Written steps stand where a model would be; no model ran and nothing was deployed. The criteria are a mapping, not a certification.",
            "proposal": world.PROPOSALS[run["proposal"]]["title"],
            "change_id": mcp.digest(state["proposal"]) if state["proposal"] else None,
            "outcome": run["status"],
            "why": run["why"],
            "tool_calls": len(calls),
            "refused_calls": sum(c["refused"] for c in calls),
            "limits": {"max_steps": run["max_steps"], "max_cents": run["max_cents"]},
            "model_price_made_up_per_million_tokens": {"in": loop.PRICE_IN, "out": loop.PRICE_OUT},
            "cost_dollars": run["spent_dollars"],
            "approval": state["approval"],
            "steps": [{k: c[k] for k in ("step", "tool", "actor", "cost_dollars", "refused")} for c in calls],
            "tests": state["tests"],
            "checks": state["checks"],
            "plan": state["plan"],
            "canary": state["canary"],
            "quarter_plan": s["quarter"],
        }
    return Response(json.dumps(data, indent=2), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="run-evidence.json"'})


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > 4096:
            return JSONResponse(mcp.error(None, -32600, "message too long"), status_code=413)
    try:
        message = json.loads(raw)
    except (ValueError, RecursionError):
        return JSONResponse(mcp.error(None, -32700, "parse error"), status_code=400)
    if isinstance(message, dict) and message.get("method") == "initialize":
        sid = open_session()
        return JSONResponse(mcp.handle(mcp.new_state(), message), headers={"Mcp-Session-Id": sid})
    sid = request.headers.get("mcp-session-id")
    if not sid:
        return JSONResponse(mcp.error(None, -32600, "send initialize first, then the Mcp-Session-Id header"), status_code=400)
    s = session(sid)
    with s["lock"]:
        s["state"]["context"] = s["state"]["context"][-40:]
        reply = mcp.handle(s["state"], message)
    return Response(status_code=202) if reply is None else JSONResponse(reply)

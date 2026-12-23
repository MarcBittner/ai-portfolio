"""REST API, MCP endpoint, token exchange and the single page."""

import threading
from collections import Counter, OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from ticket_agent import auth, evals, mcp
from ticket_agent.agent import Agent
from ticket_agent.world import SAMPLES, USERS, World

app = FastAPI(title="ticket-action-agent")
STATIC = Path(__file__).parent / "static"
MAX_DESKS, MAX_TICKETS = 200, 40
_desks: OrderedDict[str, tuple[Agent, threading.Lock]] = OrderedDict()
_guard = threading.Lock()


def desk(session: str) -> tuple[Agent, threading.Lock]:
    key = session[:64] or "shared"
    with _guard:
        if key not in _desks:
            _desks[key] = (Agent(World()), threading.Lock())
            while len(_desks) > MAX_DESKS:
                _desks.popitem(last=False)
        _desks.move_to_end(key)
        return _desks[key]


class NewTicket(BaseModel):
    caller: str
    short_description: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=3, max_length=1500)


class Decision(BaseModel):
    approver: str
    approved: bool


def state(agent: Agent) -> dict:
    world = agent.world
    tickets = [{**t, "run": {k: v for k, v in world.runs[n].items() if k != "thread"}} for n, t in reversed(world.tickets.items())]
    outcomes = Counter(r["outcome"] for r in world.runs.values())
    calls = [s for r in world.runs.values() for s in r["trace"] if s["kind"] == "tool"]
    return {"tickets": tickets, "users": world.users, "major_incident": world.major_incident,
            "metrics": {"tickets": len(world.tickets), "resolved": outcomes["resolved"],
                        "waiting_approval": outcomes["waiting_approval"], "handed_off": outcomes["handed_off"],
                        "blocked": outcomes["blocked"], "tool_calls": len(calls),
                        "tool_errors": sum(not c["ok"] for c in calls)}}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES, "people": {k: {"name": v["name"], "role": v["role"]} for k, v in USERS.items()}}


@app.get("/api/state")
def get_state(x_session: str = Header("")):
    agent, lock = desk(x_session)
    with lock:
        return state(agent)


@app.post("/api/tickets")
def create(body: NewTicket, x_session: str = Header("")):
    agent, lock = desk(x_session)
    if body.caller not in agent.world.users:
        raise HTTPException(422, "unknown caller")
    with lock:
        if len(agent.world.tickets) >= MAX_TICKETS:
            raise HTTPException(409, "the desk is full, press Reset")
        ticket = agent.world.create_ticket(body.caller, body.short_description, body.description)
        agent.on_ticket_created(ticket)
        return {"number": ticket["number"], **state(agent)}


@app.post("/api/tickets/{number}/decision")
def decision(number: str, body: Decision, x_session: str = Header("")):
    agent, lock = desk(x_session)
    with lock:
        if number not in agent.world.runs or body.approver not in agent.world.users:
            raise HTTPException(404, "no such ticket or approver")
        try:
            agent.decide(number, body.approver, body.approved)
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return state(agent)


@app.post("/api/reset")
def reset(x_session: str = Header("")):
    with _guard:
        _desks.pop(x_session[:64] or "shared", None)
    return get_state(x_session)


@app.get("/api/evals")
def run_evals(patched: bool = False, new_model: bool = False, fixed: bool = False):
    return evals.run_suite(patched, new_model, fixed)


@app.post("/oauth/demo-login")
def demo_login(user: str):
    if user not in USERS:
        raise HTTPException(404, "unknown user")
    return {"access_token": auth.user_token(user, USERS[user]["role"]), "token_type": "Bearer", "expires_in": 900}


@app.post("/oauth/token")
def token_exchange(subject_token: str, grant_type: str = "urn:ietf:params:oauth:grant-type:token-exchange"):
    if grant_type != "urn:ietf:params:oauth:grant-type:token-exchange":
        raise HTTPException(400, "unsupported_grant_type")
    try:
        token = auth.exchange(subject_token)
    except (auth.AuthError, ValueError) as exc:
        raise HTTPException(401, str(exc)) from exc
    return {"access_token": token, "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "token_type": "Bearer", "scope": " ".join(auth.verify(token)["scope"])}


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str = Header(""), x_session: str = Header("")):
    try:
        claims = auth.verify(authorization.removeprefix("Bearer "))
    except (auth.AuthError, ValueError):
        return JSONResponse({"error": "a bearer token is required"}, 401, {"WWW-Authenticate": "Bearer"})
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return JSONResponse(mcp._error(None, -32700, "send one JSON-RPC object"), 400)
    agent, lock = desk(x_session or "mcp")
    with lock:
        reply = mcp.handle(agent.world, claims, body)
    return Response(status_code=202) if reply is None else JSONResponse(reply)

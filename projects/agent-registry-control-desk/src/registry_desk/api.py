from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import Body, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, mcp
from .evalrun import suite
from .platform import Platform
from .world import SAMPLE_TICKETS, SCHOOLS

app = FastAPI(title="Agent registry control desk")
_sessions: OrderedDict[str, Platform] = OrderedDict()
_lock = Lock()


def visitor(x_session: Annotated[str, Header()] = "anon") -> str:
    return x_session[:64]


Sid = Annotated[str, Depends(visitor)]


def platform(sid: Sid) -> Platform:
    with _lock:
        p = _sessions.pop(sid, None) or Platform()
        _sessions[sid] = p
        while len(_sessions) > 100:
            _sessions.popitem(last=False)
        return p


State = Annotated[Platform, Depends(platform)]


def known_agent(p: Platform, agent_id: str) -> str:
    if agent_id not in p.agents:
        raise HTTPException(404, "no such agent")
    return agent_id


class Brief(BaseModel):
    school: Literal["harbor", "northfield"] = "harbor"


class Ticket(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Scope(BaseModel):
    scope: str


class Kill(BaseModel):
    on: bool


class ContextEdit(BaseModel):
    text: str = Field(min_length=1, max_length=400)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state(p: State) -> dict:
    return {**p.state(), "schools": SCHOOLS, "tickets": SAMPLE_TICKETS}


@app.post("/api/reset")
def reset(sid: Sid) -> dict:
    with _lock:
        _sessions.pop(sid, None)
    return {"ok": True}


@app.post("/api/brief")
def brief(body: Brief, p: State, sid: Sid) -> dict:
    return p.brief(body.school, sid)


@app.post("/api/ticket")
def ticket(body: Ticket, p: State, sid: Sid) -> dict:
    return p.ticket(body.text, sid)


@app.post("/api/agents/{agent_id}/promote")
def promote(agent_id: str, p: State) -> dict:
    return p.promote(known_agent(p, agent_id))


@app.post("/api/agents/{agent_id}/drop-scope")
def drop_scope(agent_id: str, body: Scope, p: State) -> dict:
    p.drop_scope(known_agent(p, agent_id), body.scope)
    return {"scopes": p.agents[agent_id]["scopes"]}


@app.post("/api/agents/{agent_id}/kill")
def kill(agent_id: str, body: Kill, p: State) -> dict:
    p.kill(known_agent(p, agent_id), body.on)
    return {"status": p.agents[agent_id]["status"]}


@app.post("/api/context/{key}")
def edit_context(key: str, body: ContextEdit, p: State) -> dict:
    item = p.context.get(key)
    if item is None or item["source"] == "donor_records":
        raise HTTPException(404, "no such context entry")
    p.update_context(key, body.text)
    return {"version": item["version"], "readers": p.readers(key)}


@app.post("/mcp")
def mcp_endpoint(req: Annotated[dict, Body()], p: State) -> dict:
    return mcp.handle(p, req)


@app.get("/api/eval")
def evaluation() -> dict:
    return {"classes": suite()}

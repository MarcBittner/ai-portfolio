from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .correlate import correlate
from .data import MAINTENANCE, SITES, build_messages
from .draft import clock, draft
from .evaluate import run as run_eval
from .ingest import ingest
from .tickets import Store

app = FastAPI(title="site-alarm-ticket-triage", version="0.1.0")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, Store] = OrderedDict()
MAX_SESSIONS = 200


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _store(req: Request) -> Store:
    sid = (req.headers.get("x-session") or _visitor(req) or "anon")[:64]
    if sid not in SESSIONS:
        SESSIONS[sid] = Store()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


class ReplayReq(BaseModel):
    lines: list[str] | None = Field(default=None, max_length=500)
    seed: int = 0


class DraftReq(BaseModel):
    use_llm: bool = False


class ActReq(BaseModel):
    action: str
    actor: str = Field(default="operator", max_length=40)
    note: str = Field(default="", max_length=200)


class ClockReq(BaseModel):
    minutes: int = Field(ge=0, le=1440)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/sites")
def sites() -> dict[str, Any]:
    return {
        "sites": {k: {"name": v["name"], "equipment": {e: x[0] for e, x in v["topo"].items()}} for k, v in SITES.items()},
        "maintenance": MAINTENANCE,
    }


@app.get("/api/feed")
def feed(seed: int = 0) -> dict[str, Any]:
    return {"lines": build_messages(seed % 1000)}


@app.post("/api/replay")
def replay(req: ReplayReq, request: Request) -> dict[str, Any]:
    msgs = req.lines if req.lines is not None else build_messages(req.seed % 1000)
    got = ingest(msgs)
    res = correlate(got["alarms"])
    st = _store(request)
    before = len(st.tickets)
    st.load(res["incidents"])
    return {
        "queue": {k: got[k] for k in ("received", "duplicates")} | {"dead_letter": got["dead_letter"],
                                                                      "accepted": len(got["alarms"])},
        "incidents": len(res["incidents"]),
        "new_tickets": len(st.tickets) - before,
        "suppressed": res["suppressed"],
        "tickets": st.list(),
        "audit_ok": st.chain_ok(),
        "now": clock(st.now),
    }


@app.get("/api/tickets")
def tickets(request: Request) -> dict[str, Any]:
    st = _store(request)
    return {"tickets": st.list(), "now": clock(st.now), "now_t": st.now, "audit": st.audit[-40:], "audit_ok": st.chain_ok()}


def _ticket(st: Store, tid: str) -> dict[str, Any]:
    if tid not in st.tickets:
        raise HTTPException(404, "unknown ticket")
    return st.tickets[tid]


@app.post("/api/tickets/{tid}/draft")
def draft_ep(tid: str, req: DraftReq, request: Request) -> Any:
    st = _store(request)
    t = _ticket(st, tid)
    try:
        t["draft"] = draft(t["incident"], req.use_llm, _visitor(request))
    except llm.LimitReached:
        t["draft"] = {**draft(t["incident"], False), "source": "offline rules (free model limit reached)"}
    st._log(tid, "system", "draft", t["draft"]["source"])
    return t["draft"]


@app.post("/api/tickets/{tid}/action")
def act(tid: str, req: ActReq, request: Request) -> dict[str, Any]:
    st = _store(request)
    _ticket(st, tid)
    try:
        return st.act(tid, req.action, req.actor, req.note)
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/clock")
def advance(req: ClockReq, request: Request) -> Any:
    st = _store(request)
    fired = st.advance(req.minutes)
    return JSONResponse({"now": clock(st.now), "escalations": fired, "tickets": st.list(), "audit_ok": st.chain_ok()})


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")



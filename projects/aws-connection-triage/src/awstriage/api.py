from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from . import changes, controls, drafts, evaluate, llm, mcp
from .agent import investigate
from .fixtures import KINDS, SOURCES, build

STATIC = Path(__file__).parent / "static"


def _prewarm() -> None:
    for kind in KINDS:
        inc = build(kind, 0)
        drafts.narrate(inc, investigate(inc), visitor="prewarm")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if llm.configured() and os.environ.get("PREWARM", "1") == "1":
        threading.Thread(target=_prewarm, daemon=True).start()
    yield


app = FastAPI(title="aws-connection-triage", version="0.1.0", lifespan=lifespan)
_sessions: OrderedDict[str, changes.Ledger] = OrderedDict()
_eval_cache: dict = {}


def _ledger(sid: str) -> changes.Ledger:
    sid = sid or "anon"
    if sid not in _sessions:
        _sessions[sid] = changes.Ledger()
        while len(_sessions) > 200:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def _incident(iid: str):
    kind, _, seed = iid.partition("-")
    if kind not in KINDS or not seed.isdigit():
        raise HTTPException(404, "unknown incident")
    return build(kind, int(seed))


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/incidents")
def incidents():
    return [{"id": f"{k}-0", "kind": k, "title": build(k, 0).title} for k in KINDS]


@app.get("/api/incidents/{iid}/evidence")
def evidence(iid: str):
    inc = _incident(iid)
    return {"id": inc.id, "title": inc.title, "sources": SOURCES, "evidence": inc.sources}


@app.post("/api/incidents/{iid}/investigate")
def investigate_incident(iid: str, x_session: str = Header(default="")):
    inc = _incident(iid)
    a = investigate(inc)
    f = a["findings"][0] if a["findings"] else None
    led = _ledger(x_session)
    props = changes.propose(inc.id, f) if f else []
    led.register([p for p in props if p.id not in led.actions])
    a.update(actions=[led.actions[p.id].as_dict() for p in props], explanation=drafts.explanation(inc, a), partner_note=drafts.partner_note(inc, a))
    return a


@app.post("/api/incidents/{iid}/narrate")
def narrate(iid: str, x_session: str = Header(default=""), x_forwarded_for: str = Header(default="")):
    inc = _incident(iid)
    return drafts.narrate(inc, investigate(inc), visitor=x_forwarded_for.split(",")[0].strip() or x_session)


class Approve(BaseModel):
    approver: str


@app.post("/api/actions/{action_id}/approve")
def approve(action_id: str, body: Approve, x_session: str = Header(default="")):
    led = _ledger(x_session)
    if action_id not in led.actions:
        raise HTTPException(404, "investigate the incident first")
    try:
        return led.approve(action_id, body.approver).as_dict()
    except PermissionError as e:
        raise HTTPException(409, f"blocked by policy: {e}") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/actions/{action_id}/apply")
def apply(action_id: str, x_session: str = Header(default="")):
    led = _ledger(x_session)
    if action_id not in led.actions:
        raise HTTPException(404, "investigate the incident first")
    try:
        return led.apply(action_id).as_dict()
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/audit")
def audit(x_session: str = Header(default="")):
    return _ledger(x_session).audit


@app.get("/api/controls/{cid}")
def control(cid: str):
    c = controls.lookup(cid)
    if not c:
        raise HTTPException(404, "unknown control")
    return c


@app.get("/api/eval")
def eval_report():
    if not _eval_cache:
        t0 = time.monotonic()
        _eval_cache.update(evaluate.run(), seconds=round(time.monotonic() - t0, 2))
    return _eval_cache


@app.post("/mcp")
def mcp_endpoint(body: dict):
    res = mcp.handle(body)
    return Response(status_code=202) if res is None else res


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import actions, drafts, evaluate, llm
from .analyse import analyse
from .fixtures import KINDS, build

STATIC = Path(__file__).parent / "static"


def _prewarm() -> None:
    for kind in KINDS:
        inc = build(kind, 0)
        drafts.narrate(inc, analyse(inc), visitor="prewarm")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if llm.configured() and os.environ.get("PREWARM", "1") == "1":
        threading.Thread(target=_prewarm, daemon=True).start()
    yield


app = FastAPI(title="gpu-cluster-incident-assistant", version="0.1.0", lifespan=lifespan)
_sessions: OrderedDict[str, dict] = OrderedDict()
_eval_cache: dict = {}


def _session(sid: str) -> dict:
    sid = sid or "anon"
    if sid not in _sessions:
        _sessions[sid] = {"ledger": actions.Ledger(), "analyses": {}}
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
    return {"id": inc.id, "title": inc.title, "job": inc.job, "evidence": inc.evidence()}


@app.post("/api/incidents/{iid}/analyze")
def analyze(iid: str, x_session: str = Header(default="")):
    inc = _incident(iid)
    s = _session(x_session)
    a = analyse(inc)
    props = actions.propose(inc.id, inc.job["nodes"], a["findings"][0]) if a["findings"] else []
    led = s["ledger"]
    led.register([p for p in props if p.id not in led.actions])
    shown = [led.actions[p.id] for p in props]
    f = a["findings"][0] if a["findings"] else None
    a.update(
        title=inc.title,
        actions=[p.as_dict() for p in shown],
        customer_message=drafts.customer_message(inc, a),
        vendor_ticket=drafts.vendor_ticket(inc, a),
        runbook=drafts.RUNBOOK.get(f["cause"], []) if f else [],
        alert_rule=drafts.alert_rule(f["cause"]) if f else None,
    )
    s["analyses"][inc.id] = a
    return a


@app.post("/api/incidents/{iid}/narrate")
def narrate(iid: str, x_session: str = Header(default=""), x_forwarded_for: str = Header(default="")):
    inc = _incident(iid)
    return drafts.narrate(inc, analyse(inc), visitor=x_forwarded_for.split(",")[0].strip() or x_session)


class Approve(BaseModel):
    approver: str


@app.post("/api/actions/{action_id}/approve")
def approve(action_id: str, body: Approve, x_session: str = Header(default="")):
    led = _session(x_session)["ledger"]
    if action_id not in led.actions:
        raise HTTPException(404, "analyze the incident first")
    try:
        return led.approve(action_id, body.approver).as_dict()
    except PermissionError as e:
        raise HTTPException(409, f"blocked: {e}") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/actions/{action_id}/apply")
def apply(action_id: str, x_session: str = Header(default="")):
    led = _session(x_session)["ledger"]
    if action_id not in led.actions:
        raise HTTPException(404, "analyze the incident first")
    try:
        return led.apply(action_id).as_dict()
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/audit")
def audit(x_session: str = Header(default="")):
    return _session(x_session)["ledger"].audit


@app.get("/api/eval")
def eval_report():
    if not _eval_cache:
        t0 = time.monotonic()
        _eval_cache.update(evaluate.run(), seconds=round(time.monotonic() - t0, 2))
    return _eval_cache


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

"""FastAPI service: read a request, plan it, approve and apply it, inspect the audit log and drift."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from lifecycle import __version__, agent, drift, evaluate, llm, scripts
from lifecycle.corpus import SAMPLES
from lifecycle.execute import apply_plan, end_state
from lifecycle.tenant import Tenant

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 100
app = FastAPI(title="saas-endpoint-lifecycle-automation", version=__version__)
_sessions: OrderedDict[str, dict] = OrderedDict()
_lock = Lock()


class Req(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    text: str = Field(default="", max_length=1500)
    use_model: bool = False
    approve: bool = False
    fail: str | None = None
    seq: int | None = None


def _sess(sid: str) -> dict:
    with _lock:
        if sid not in _sessions:
            _sessions[sid] = {"tenant": Tenant.seeded(), "plan": None}
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(sid)
        return _sessions[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.enabled()}


@app.get("/samples")
def samples() -> dict:
    return {"samples": SAMPLES, "gateway": llm.enabled()}


@app.post("/plan")
def plan(req: Req, request: Request) -> dict:
    s = _sess(req.sid)
    if not req.text.strip():
        raise HTTPException(422, "text is required")
    s["plan"] = agent.analyze(req.text, s["tenant"], req.use_model, _visitor(request))
    return s["plan"]


@app.post("/apply")
def apply(req: Req) -> dict:
    s = _sess(req.sid)
    if not s["plan"]:
        raise HTTPException(409, "plan a request first")
    t = s["tenant"]
    out = apply_plan(t, s["plan"], req.approve, req.fail)
    problems = end_state(t, s["plan"]["event"]) if out["status"] == "complete" else None
    return {**out, "end_state_problems": problems, "chain": t.verify_chain()}


@app.get("/audit")
def audit(sid: str) -> dict:
    t = _sess(sid)["tenant"]
    return {"entries": t.audit, "chain": t.verify_chain()}


@app.post("/tamper")
def tamper(req: Req) -> dict:
    t = _sess(req.sid)["tenant"]
    if req.seq is None or not 1 <= req.seq <= len(t.audit):
        raise HTTPException(422, "seq out of range")
    t.audit[req.seq - 1]["result"] = "edited by hand"
    return {"chain": t.verify_chain()}


@app.get("/drift")
def drift_scan(sid: str) -> dict:
    return drift.scan(_sess(sid)["tenant"])


@app.get("/scripts")
def render_scripts(sid: str) -> dict:
    p = _sess(sid)["plan"]
    if not p:
        raise HTTPException(409, "plan a request first")
    out = scripts.render(p)
    return {**out, "python_parses": scripts.python_parses(out["python"])}


@app.post("/reset")
def reset(req: Req) -> dict:
    with _lock:
        _sessions.pop(req.sid, None)
    _sess(req.sid)
    return {"ok": True}


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

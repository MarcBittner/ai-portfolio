from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, evals, llm
from .estate import SEASONS, sample

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 500
MAX_NOTES = 30

app = FastAPI(title="marketplace-infra-fix-queue", docs_url=None, redoc_url=None)
_sessions: OrderedDict[str, dict] = OrderedDict()
_lock = threading.Lock()


class Ask(BaseModel):
    session: str = Field(min_length=1, max_length=64)
    season: str = "normal"
    days: int = Field(10, ge=1, le=60)
    id: str = Field("", max_length=64)


def _session(key: str) -> dict:
    with _lock:
        if key not in _sessions:
            _sessions[key] = {"estate": sample(), "log": [], "notes": 0}
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(key)
        return _sessions[key]


def _view(s: dict, ask: Ask) -> dict:
    estate = s["estate"]
    return {
        "totals": engine.totals(estate, ask.season),
        "plan": engine.plan(estate, ask.season, ask.days),
        "findings": engine.findings(estate, ask.season),
        "log": s["log"],
    }


@app.exception_handler(engine.PlanError)
async def _plan_error(_: Request, exc: engine.PlanError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/state")
def state(ask: Ask):
    return _view(_session(ask.session), ask)


@app.post("/api/approve")
def approve(ask: Ask):
    s = _session(ask.session)
    with _lock:
        before = engine.totals(s["estate"], ask.season)
        engine.apply(s["estate"], ask.id)
        after = engine.totals(s["estate"], ask.season)
        s["log"].append({"title": engine.BY_ID[ask.id].title, "season": SEASONS[ask.season]["name"],
                         "risk": [before["risk"], after["risk"]], "bill": [before["bill"], after["bill"]]})
    return _view(s, ask)


@app.post("/api/cut")
def cut(ask: Ask):
    return engine.judge_cut(ask.id, _session(ask.session)["estate"], ask.season)


@app.post("/api/reset")
def reset(ask: Ask):
    with _lock:
        _sessions.pop(ask.session, None)
    return _view(_session(ask.session), ask)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


@app.post("/api/note")
def note(ask: Ask, request: Request):
    """Without an id: a note on the whole plan. With an id: the tradeoff of that fix."""
    s = _session(ask.session)
    engine.risk_per_month({}, (0, 0), 0, ask.season)
    if s["notes"] >= MAX_NOTES:
        raise engine.PlanError("model note limit reached for this session", 429)
    s["notes"] += 1
    if ask.id:
        fix = engine.BY_ID.get(ask.id)
        if fix is None or not fix.broken(s["estate"]):
            raise engine.PlanError("no open finding with that id", 404)
        return llm.tradeoff_note(engine.price(fix, s["estate"], ask.season), _visitor(request)).json()
    plan = engine.plan(s["estate"], ask.season, ask.days)
    if not plan:
        return llm.Wording("Nothing worth doing fits in those days.", "offline", "empty plan").json()
    return llm.plan_note(plan, SEASONS[ask.season]["name"], _visitor(request)).json()


@app.get("/api/eval")
def run_eval():
    return {"rows": evals.run()}

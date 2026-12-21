import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agrd import __version__, core
from agrd.data import AGENTS, ASKS, DEFAULT_WEIGHTS, INTEGRATIONS, METRICS, POLICIES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-governance-roadmap-desk", version=__version__)
_lock = threading.Lock()
SIGNALS: dict[str, int] = {}
AUDIT: list[dict] = []
MAX_AUDIT = 500


class Weights(BaseModel):
    demand: float = Field(DEFAULT_WEIGHTS["demand"], ge=0, le=10)
    revenue: float = Field(DEFAULT_WEIGHTS["revenue"], ge=0, le=10)
    impact: float = Field(DEFAULT_WEIGHTS["impact"], ge=0, le=10)
    ease: float = Field(DEFAULT_WEIGHTS["ease"], ge=0, le=10)
    weeks_per_month: int = Field(6, ge=1, le=20)


class Signal(BaseModel):
    ask_id: str
    partners: int = Field(1, ge=1, le=10)


class Translate(BaseModel):
    policy: str
    integration: str


class Call(BaseModel):
    agent: str = Field(max_length=60)
    tool: str = Field(max_length=60)
    scope: str = Field(max_length=120)


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return {"asks": ASKS, "integrations": INTEGRATIONS, "policies": POLICIES, "agents": AGENTS,
            "defaults": {**DEFAULT_WEIGHTS, "weeks_per_month": 6}, "metrics": core.metric_report()}


@app.post("/api/plan")
def plan(w: Weights):
    weights = {k: getattr(w, k) for k in DEFAULT_WEIGHTS}
    try:
        ranked = core.rank(weights, dict(SIGNALS))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"ranked": ranked, "plan": core.plan(ranked, w.weeks_per_month),
            "integrations": core.integration_ranking(ranked), "signals": dict(SIGNALS)}


@app.post("/api/signal")
def signal(s: Signal):
    if s.ask_id not in {a["id"] for a in ASKS}:
        raise HTTPException(404, "unknown ask")
    with _lock:
        SIGNALS[s.ask_id] = SIGNALS.get(s.ask_id, 0) + s.partners
    return {"signals": dict(SIGNALS)}


@app.post("/api/signal/reset")
def reset():
    with _lock:
        SIGNALS.clear()
        AUDIT.clear()
    return {"signals": {}}


@app.post("/api/translate")
def translate(t: Translate):
    if t.policy not in POLICIES or t.integration not in INTEGRATIONS:
        raise HTTPException(404, "unknown policy or integration")
    return core.translate(t.policy, t.integration)


@app.post("/api/check")
def check(c: Call):
    with _lock:
        rec = core.check_call(c.agent, c.tool, c.scope, AUDIT)
        if len(AUDIT) > MAX_AUDIT:
            del AUDIT[0]
    return rec


@app.get("/api/audit")
def audit():
    return {"log": AUDIT[-50:]}

from __future__ import annotations

from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import actions, agent, capacity, explain, slo, telemetry
from .evaluate import run as run_eval

app = FastAPI(title="cyber-range-cloud-reliability-planner", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
_eval: dict[str, Any] = {}


@lru_cache(maxsize=1)
def _incidents() -> dict[str, telemetry.Incident]:
    return telemetry.seeded()


@lru_cache(maxsize=16)
def _investigation(key: str) -> dict[str, Any]:
    return agent.investigate(_incident(key))


def _incident(key: str) -> telemetry.Incident:
    inc = _incidents().get(key)
    if inc is None:
        raise HTTPException(404, "unknown incident")
    return inc


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = {"approved": set(), "audit": []}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _log(s: dict[str, Any], inc: telemetry.Incident, action: str, what: str) -> None:
    fire = inc.alert["fired_at"]
    s["audit"].append({"incident": inc.key, "action": action, "what": what, "at": inc.clock(fire + 2 + len(s["audit"]))})


class InvReq(BaseModel):
    incident: str = Field(max_length=40)
    use_llm: bool = False


class ActReq(BaseModel):
    incident: str = Field(max_length=40)
    action: str = Field(max_length=40)
    session: str = Field(default="anon", max_length=64)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "cyber-range-cloud-reliability-planner"}


@app.get("/api/incidents")
def incidents() -> list[dict[str, Any]]:
    return [{"key": k, "name": telemetry.SEEDED_KEYS[k], "title": i.title, "alert": i.alert["name"],
             "region": i.alert["region"]} for k, i in _incidents().items()]


@app.get("/api/incidents/{key}")
def incident(key: str) -> dict[str, Any]:
    inc = _incident(key)
    return {"key": key, "title": inc.title, "alert": {**inc.alert, "at": inc.clock(inc.alert["fired_at"])},
            "onset": inc.clock(inc.t0), "minutes": telemetry.N, "start": inc.clock(0),
            "series": {f"{m}|{r}": inc.series[(m, r)][::2] for (m, r) in inc.series},
            "slo_spinup_min": telemetry.SLO_SPINUP_MIN}


@app.post("/api/investigate")
def investigate(req: InvReq, request: Request) -> dict[str, Any]:
    _incident(req.incident)
    inv = _investigation(req.incident)
    return {**inv, "summary": explain.summarize(inv, req.use_llm, _visitor(request)),
            "actions": [a for a in actions.CATALOG]}


@app.get("/api/incidents/{key}/evidence/{eid}")
def evidence(key: str, eid: str) -> dict[str, Any]:
    _incident(key)
    for e in _investigation(key)["evidence"]:
        if e["id"] == eid:
            return e
    raise HTTPException(404, "no such evidence")


@app.post("/api/actions/propose")
def propose(req: ActReq) -> dict[str, Any]:
    inc = _incident(req.incident)
    if req.action not in actions.CATALOG:
        raise HTTPException(404, "unknown action")
    p = actions.propose(inc, req.action)
    s = _session(req.session)
    _log(s, inc, "proposed", p["title"] + (" (blocked by a pre-check)" if p["blocked"] else ""))
    return {**p, "approved": (req.incident, req.action) in s["approved"]}


@app.post("/api/actions/approve")
def approve(req: ActReq) -> dict[str, Any]:
    inc = _incident(req.incident)
    if req.action not in actions.CATALOG:
        raise HTTPException(404, "unknown action")
    p = actions.propose(inc, req.action)
    s = _session(req.session)
    if p["blocked"]:
        bad = next(c["text"] for c in p["checks"] if not c["ok"])
        _log(s, inc, "refused", f"approve {p['title']}: {bad}")
        raise HTTPException(422, f"blocked by a pre-check: {bad}")
    s["approved"].add((req.incident, req.action))
    _log(s, inc, "approved", p["title"])
    return {"approved": True, "audit": s["audit"]}


@app.post("/api/actions/execute")
def execute(req: ActReq) -> dict[str, Any]:
    inc = _incident(req.incident)
    if req.action not in actions.CATALOG:
        raise HTTPException(404, "unknown action")
    s = _session(req.session)
    if (req.incident, req.action) not in s["approved"]:
        _log(s, inc, "refused", f"execute {actions.CATALOG[req.action]['title']}: no recorded approval")
        raise HTTPException(409, "mutating action needs a recorded approval")
    r = actions.execute(inc, req.action)
    s["approved"].discard((req.incident, req.action))
    _log(s, inc, "executed (simulated)", f"{actions.CATALOG[req.action]['title']}: {r['effect'].replace('_', ' ')}")
    return {**r, "audit": s["audit"]}


@app.get("/api/audit")
def audit(session: str = "anon") -> dict[str, Any]:
    return {"audit": _session(session)["audit"]}


@app.get("/api/slo/rules", response_class=PlainTextResponse)
def rules() -> str:
    return slo.prometheus_rules()


@app.get("/api/readiness")
def readiness(waves: bool = False, down_cloud: str = "", down_zones: int = 0) -> dict[str, Any]:
    if down_cloud and down_cloud not in capacity.PLAN["clouds"]:
        raise HTTPException(404, "unknown cloud")
    down = {down_cloud: max(0, min(down_zones, 3))} if down_cloud else {}
    return capacity.readiness(down_zones=down, waves=waves)


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    if not _eval:
        _eval.update(run_eval())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

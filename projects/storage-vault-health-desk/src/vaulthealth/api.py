from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import brief, detect, fleet, llm, plan
from .evaluate import run as run_eval

app = FastAPI(title="storage-vault-health-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
_eval: dict[str, Any] = {}


class Req(BaseModel):
    scenario: str = Field(default="rack-power", max_length=32)
    session: str = Field(default="anon", max_length=64)
    mode: str = Field(default="wave", pattern="^(wave|all)$")
    use_llm: bool = False


def _session(r: Req) -> dict[str, Any]:
    if r.scenario not in fleet.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    key = f"{r.session}:{r.scenario}"
    s = _sessions.get(key)
    if s is None:
        s = _sessions[key] = {"fleet": fleet.scenario(r.scenario), "approved": None, "audit": []}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(key)
    return s


def _pods(s: dict[str, Any], mode: str) -> list[str]:
    return plan.pending(s["fleet"]) if mode == "all" else plan.next_wave(s["fleet"])


def _audit(s: dict[str, Any], action: str, detail: str) -> None:
    s["audit"].append({"n": len(s["audit"]) + 1, "action": action, "detail": detail})


def _plan(s: dict[str, Any], mode: str) -> dict[str, Any]:
    pods = _pods(s, mode)
    return {"mode": mode, "ids": pods, **plan.check(s["fleet"], pods),
            "backlog": len(plan.pending(s["fleet"])), **plan.waves_needed(s["fleet"])}


def _board(s: dict[str, Any]) -> dict[str, Any]:
    f = s["fleet"]
    return {"vaults": detect.scoreboard(f), "alerts": detect.alerts(f), "audit": s["audit"],
            "slo": {"target": fleet.SLO_TARGET, "budget_min": fleet.SLO_BUDGET_MIN},
            "pods": [{"id": p.id, "vault": p.vault, "rack": p.rack, "up": p.up,
                      "failed": len(p.failed), "patched": p.patched} for p in f.pods.values()]}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/scenarios")
def scenarios() -> dict[str, str]:
    return fleet.SCENARIOS


@app.post("/api/board")
def board(r: Req) -> dict[str, Any]:
    return _board(_session(r))


@app.post("/api/reset")
def reset(r: Req) -> dict[str, Any]:
    _sessions.pop(f"{r.session}:{r.scenario}", None)
    return _board(_session(r))


@app.post("/api/incident")
def incident(r: Req, request: Request) -> dict[str, Any]:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return brief.incident(detect.alerts(_session(r)["fleet"]), r.use_llm, visitor)


@app.post("/api/plan")
def plan_ep(r: Req) -> dict[str, Any]:
    return _plan(_session(r), r.mode)


@app.post("/api/approve")
def approve(r: Req) -> dict[str, Any]:
    s = _session(r)
    p = _plan(s, r.mode)
    if not p["ids"]:
        raise HTTPException(409, "nothing can be rebooted right now")
    if p["blocked"]:
        bad = ", ".join(c["vault"] for c in p["checks"] if not c["ok"])
        _audit(s, "refused", f"reboot of {p['pods']} pods would leave no spare shard in {bad}")
        raise HTTPException(422, f"refused: no spare shard would remain in {bad}")
    s["approved"] = p["ids"]
    _audit(s, "approved", f"wave of {p['pods']} pods")
    return _board(s)


@app.post("/api/apply")
def apply(r: Req) -> dict[str, Any]:
    s = _session(r)
    wave = s["approved"]
    if not wave:
        _audit(s, "refused", "apply attempted without approval")
        raise HTTPException(409, "approval required before apply")
    s["approved"] = None
    if plan.check(s["fleet"], wave)["blocked"]:
        _audit(s, "refused", "fleet changed since approval")
        raise HTTPException(422, "refused: fleet changed since approval")
    plan.apply_wave(s["fleet"], wave)
    _audit(s, "applied (simulated)", f"patched {len(wave)} pods")
    return _board(s)


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if not _eval:
        _eval.update(run_eval())
    return _eval


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(scenario: str = "rack-power") -> str:
    if scenario not in fleet.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return detect.metrics_text(fleet.scenario(scenario))


@app.get("/alert-rules.yml", response_class=PlainTextResponse)
def rules() -> str:
    return detect.ALERT_RULES


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, audit, drift, evalrun, gate, scenarios, slo, triage

HERE = Path(__file__).parent
SCENARIOS = scenarios.build()
LOG = audit.AuditLog()
app = FastAPI(title="Multicloud release drift gate", version=__version__)


class Analyze(BaseModel):
    scenario: str | None = None
    plan: dict | None = None
    logs: list[str] = Field(default_factory=list, max_length=50)
    restore_age_days: int = Field(default=0, ge=0, le=10_000)
    explain: bool = True


class Decision(BaseModel):
    scenario: str = Field(max_length=40)
    approve: bool
    approver: str = Field(min_length=1, max_length=40)


def evaluate(plan, ratios, restore_age_days):
    found = drift.findings(plan)
    budget = slo.assess(ratios)
    return found, budget, gate.decide(found, budget, restore_age_days)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__,
            "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/scenarios")
def list_scenarios():
    out = []
    for key, s in SCENARIOS.items():
        _, budget, decision = evaluate(s["plan"], s["slo"], s["restore_age_days"])
        out.append({"id": key, "title": s["title"], "note": s["note"],
                    "verdict": decision["verdict"], "alert": budget["alert"]})
    return out


@app.get("/api/scenarios/{key}/plan")
def scenario_plan(key: str):
    if key not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return SCENARIOS[key]["plan"]


@app.post("/api/analyze")
def analyze(body: Analyze, request: Request):
    if body.scenario:
        s = SCENARIOS.get(body.scenario)
        if not s:
            raise HTTPException(404, "unknown scenario")
        plan, logs, ratios, age = s["plan"], s["logs"], s["slo"], s["restore_age_days"]
    elif body.plan is not None:
        plan, logs, ratios, age = body.plan, body.logs, scenarios.OK, body.restore_age_days
    else:
        raise HTTPException(422, "send a scenario id or a plan")
    try:
        found, budget, decision = evaluate(plan, ratios, age)
    except drift.PlanError as exc:
        raise HTTPException(422, str(exc)) from exc
    cause = None
    if body.explain and decision["verdict"] == "HOLD":
        visitor = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        cause = triage.triage(found, logs, visitor=visitor)
    return {"findings": found, "logs": logs, "slo": budget, "restore_age_days": age,
            "decision": {**decision, "action_text": gate.ACTIONS[decision["action"]]},
            "triage": cause}


@app.post("/api/decide")
def decide(body: Decision):
    s = SCENARIOS.get(body.scenario)
    if not s:
        raise HTTPException(404, "unknown scenario")
    found, _, decision = evaluate(s["plan"], s["slo"], s["restore_age_days"])
    # The action is recomputed here so a client cannot approve something the gate did not propose.
    return LOG.append(environment=body.scenario, approver=body.approver,
                      action=decision["action"], approved=body.approve,
                      findings=[f["id"] for f in found], executed="simulated" if body.approve
                      else "no")


@app.get("/api/audit")
def audit_log():
    entries = list(LOG.entries)
    return {"chain_ok": audit.verify(entries), "entries": entries[-20:]}


@app.get("/api/eval")
def evaluation():
    report = json.loads(evalrun.REPORT.read_text()) if evalrun.REPORT.exists() else None
    return {"rules_now": evalrun.summarise(evalrun.run()), "model_recorded": report}

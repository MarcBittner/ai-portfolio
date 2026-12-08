from __future__ import annotations

import asyncio
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from orr import __version__, checks, evidence, incidents, linking, llm, narrate, review, slo
from orr.data import POSTMORTEMS, SERVICES
from orr.evaluate import run_eval

app = FastAPI(title="operational-readiness-review-agent", version=__version__)
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, object] = OrderedDict()
MAX_RUNS = 60
_lock = threading.Lock()
_eval_cache: dict = {}

EFFECT = {
    "publish_slos": "Simulated: pull request opened on the {service} Pulumi stack with {slis} SLOs, the {policy_state}-state budget policy and {burn_rules} burn-rate rules.",
    "open_gap_tickets": "Simulated: {n} readiness-gap tickets filed for {service}: {checks}.",
    "hold_launch": "Simulated: launch gate for {service} set to hold until {until} pass.",
    "schedule_rereview": "Simulated: follow-up review of {service} booked in {days} days.",
    "rollback_deploy": "Simulated: {service} rolled back from {from_version} to {to_version}. Runbook check: error ratio under 0.5% within 10 minutes.",
    "revert_config": "Simulated: {key} on {service} set back to {value}. Runbook check: rejected requests stop within 5 minutes.",
    "scale_out": "Simulated: {service} scaled from {from_nodes} to {to_nodes} nodes. Runbook check: utilisation under 70% and wait time back under 250 ms.",
    "trip_breaker": "Simulated: circuit breaker opened on {dependency} for {service}; retries stop and the fallback serves queued work.",
    "tune_alert": "Simulated: {alert} on {scope} now waits {for_minutes} minutes and files a {severity} instead of paging.",
    "open_gap_ticket": "Simulated: readiness-gap ticket filed for {service} check {check} ({title}).",
}


class ReviewRequest(BaseModel):
    service: str


class RunRequest(BaseModel):
    scenario: str
    seed: int = Field(default=0, ge=0, le=99)


class Decision(BaseModel):
    approve: bool


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _store(run) -> None:
    with _lock:
        RUNS[run.id] = run
        while len(RUNS) > MAX_RUNS:
            RUNS.popitem(last=False)


def _get(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


def _view(run) -> dict:
    base = {"id": run.id, "kind": run.kind, "actions": run.actions, "narration": run.narration, "audit": run.audit.entries, "audit_intact": run.audit.verify()}
    if run.kind == "review":
        return {**base, **run.payload}
    inc = run.incident
    return {**base, "incident": {k: inc[k] for k in ("id", "scenario", "seed", "service", "title", "alert", "alert_history")}, "steps": run.steps, "verdict": run.verdict,
            "recommendation": run.recommendation, "gap": run.gap}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/services")
def services() -> dict:
    rows = []
    for sid, s in SERVICES.items():
        r = checks.review(sid)
        rows.append({"id": sid, "name": s["name"], "tier": s["tier"], "overall": r["overall"], "verdict": r["verdict"], "budget": slo.propose(sid)["policy"]["state"]})
    return {"services": rows, "gateway": llm.configured()}


@app.get("/api/maturity")
def maturity() -> dict:
    return {**linking.maturity(), "patterns": linking.patterns(), "postmortems": [{k: p[k] for k in ("id", "date", "title", "services")} for p in POSTMORTEMS]}


@app.get("/api/scenarios")
def scenarios() -> dict:
    order = sorted(incidents.SCENARIOS, key=lambda x: incidents.GUIDED.index(x) if x in incidents.GUIDED else 99)
    return {"scenarios": [{"id": s, "title": incidents.TITLES[s], "service": incidents.SERVICE_OF[s], "guided": s in incidents.GUIDED} for s in order]}


@app.post("/api/reviews")
def create_review(req: ReviewRequest) -> dict:
    if req.service not in SERVICES:
        raise HTTPException(422, f"service must be one of {', '.join(SERVICES)}")
    run = review.build(req.service, uuid.uuid4().hex[:10])
    _store(run)
    return _view(run)


@app.post("/api/runs")
def create_run(req: RunRequest) -> dict:
    if req.scenario not in incidents.SCENARIOS:
        raise HTTPException(422, f"scenario must be one of {', '.join(incidents.SCENARIOS)}")
    run = incidents.investigate(incidents.generate(req.scenario, req.seed), uuid.uuid4().hex[:10])
    _store(run)
    return _view(run)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return _view(_get(run_id))


@app.get("/api/runs/{run_id}/series")
def series(run_id: str, metric: str) -> dict:
    run = _get(run_id)
    if run.kind != "incident" or metric not in run.incident["metrics"]:
        raise HTTPException(404, "no such series")
    return {"metric": metric, "values": run.incident["metrics"][metric], "onset": incidents._onset(run.incident), "changes": run.incident["changes"]}


@app.get("/api/runs/{run_id}/evidence/{eid}")
def run_evidence(run_id: str, eid: str) -> dict:
    run = _get(run_id)
    found = getattr(run, "evidence", {}).get(eid)
    if not found:
        raise HTTPException(404, "no such evidence")
    return found


@app.get("/api/evidence/{path:path}")
def dossier_evidence(path: str) -> dict:
    found = evidence.resolve(path)
    if found is None:
        raise HTTPException(404, "no such evidence")
    return {"id": path, "content": found}


@app.post("/api/runs/{run_id}/narrate")
async def narrate_run(run_id: str, request: Request) -> dict:
    run = _get(run_id)
    if run.narration is None:
        run.narration = await asyncio.to_thread(narrate.narrate, run, _visitor(request))
        run.audit.add("agent", "summary_written", {"source": run.narration["source"], "tier": run.narration["tier"]})
    return {"narration": run.narration}


def _effect(action: dict) -> str:
    args = dict(action["args"])
    if action["tool"] == "open_gap_tickets":
        args.update(n=len(args["checks"]), checks=", ".join(args["checks"]))
    if action["tool"] == "publish_slos":
        args["slis"] = len(args["slis"])
    if action["tool"] == "hold_launch":
        args["until"] = ", ".join(args["until"])
    return EFFECT[action["tool"]].format(**args)


@app.post("/api/runs/{run_id}/actions/{action_id}/decide")
def decide(run_id: str, action_id: str, d: Decision) -> dict:
    run = _get(run_id)
    action = next((a for a in run.actions if a["id"] == action_id), None)
    if not action:
        raise HTTPException(404, "no such action")
    if action["status"] != "awaiting_approval":
        raise HTTPException(409, f"action already {action['status']}")
    action["status"] = "approved" if d.approve else "rejected"
    action["effect"] = _effect(action) if d.approve else "Rejected; nothing was changed."
    run.audit.add("human", action["status"], {"action": action_id, "tool": action["tool"]})
    if d.approve:
        run.audit.add("system", "executed_simulated", {"action": action_id, "tool": action["tool"]})
    return _view(run)


@app.get("/api/eval")
async def evaluation() -> dict:
    if not _eval_cache:
        _eval_cache.update(await asyncio.to_thread(run_eval))
    return _eval_cache

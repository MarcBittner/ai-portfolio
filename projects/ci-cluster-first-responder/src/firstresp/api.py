from __future__ import annotations

import asyncio
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from firstresp import __version__, agent, automation, llm, narrate, sim, tools
from firstresp.evaluate import run_eval

app = FastAPI(title="ci-cluster-first-responder", version=__version__)
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, agent.Run] = OrderedDict()
MAX_RUNS = 40
_lock = threading.Lock()
_eval_cache: dict = {}

EFFECT = {
    "rollback_release": "Simulated: {service} in {cluster} rolled back to {to_version}. Runbook check: job failure rate under 2% within 10 minutes.",
    "revert_config": "Simulated: {key} in {cluster} set back to {value}. Runbook check: limit messages in job logs stop within 5 minutes.",
    "shift_runners": "Simulated: new jobs in {cluster} shifted to {shift_to}. Runbook check: {shift_to} stays under its failure threshold.",
    "cap_namespace_jobs": "Simulated: {namespace} capped at {max_jobs_per_min} jobs per minute. Runbook check: node CPU under 70%.",
    "open_merge_request": "Simulated: merge request opened in {repo}: {title}. Nothing is merged until a reviewer approves it there.",
    "tune_alert": "Simulated: {alert} on {scope} now fires at {threshold} only when held for {for_minutes} minutes.",
}


class RunRequest(BaseModel):
    scenario: str
    seed: int = Field(default=0, ge=0, le=99)


class Decision(BaseModel):
    approve: bool


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _run(run_id: str) -> agent.Run:
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


def _view(run: agent.Run) -> dict:
    inc = run.incident
    return {"id": run.id, "incident": {"id": inc["id"], "scenario": inc["scenario"], "seed": inc["seed"],
                                       "title": inc["title"], "alert": inc["alert"]},
            "steps": run.steps, "verdict": run.verdict, "recommendation": run.recommendation,
            "actions": run.actions, "narration": run.narration, "audit": run.audit.entries,
            "audit_intact": run.audit.verify(), "evidence_ids": list(run.evidence)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {"scenarios": [{"id": s, "title": sim.TITLES[s], "guided": s in sim.GUIDED} for s in sim.SCENARIOS],
            "gateway": llm.configured()}


@app.post("/api/runs")
def create_run(req: RunRequest) -> dict:
    if req.scenario not in sim.SCENARIOS:
        raise HTTPException(422, f"scenario must be one of {', '.join(sim.SCENARIOS)}")
    run = agent.investigate(sim.generate(req.scenario, req.seed), uuid.uuid4().hex[:10])
    with _lock:
        RUNS[run.id] = run
        while len(RUNS) > MAX_RUNS:
            RUNS.popitem(last=False)
    return _view(run)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return _view(_run(run_id))


@app.get("/api/runs/{run_id}/series")
def series(run_id: str, metric: str, scope: str) -> dict:
    run = _run(run_id)
    try:
        return {"metric": metric, "scope": scope, "values": run.incident["metrics"][metric][scope]}
    except KeyError as exc:
        raise HTTPException(404, "no such series") from exc


@app.get("/api/runs/{run_id}/evidence/{eid}")
def evidence(run_id: str, eid: str) -> dict:
    run = _run(run_id)
    if eid not in run.evidence:
        raise HTTPException(404, "no such evidence")
    return run.evidence[eid]


@app.post("/api/runs/{run_id}/narrate")
async def narrate_run(run_id: str, request: Request) -> dict:
    run = _run(run_id)
    if run.narration is None:
        run.narration = await asyncio.to_thread(narrate.narrate, run, _visitor(request))
        run.audit.add("agent", "handoff_written", {"source": run.narration["source"], "tier": run.narration["tier"]})
    return {"narration": run.narration}


@app.get("/api/runs/{run_id}/automation")
def get_automation(run_id: str) -> dict:
    return automation.build(_run(run_id))


@app.post("/api/runs/{run_id}/automation/propose")
def propose_automation(run_id: str) -> dict:
    run = _run(run_id)
    if any(a["tool"] == "open_merge_request" for a in run.actions):
        raise HTTPException(409, "merge request already proposed")
    auto = automation.build(run)
    files = [auto["runbook_path"]] + (["alerts/ci-first-responder.rules.yml"] if auto["alert_rule"] else [])
    args = {"repo": automation.REPO, "title": f"{run.verdict['label']}: runbook and alert rule from {run.incident['id']}", "files": files}
    err = tools.validate_proposal(run.incident, "open_merge_request", args)
    if err:
        raise HTTPException(422, err)
    action = {"id": f"A{len(run.actions) + 1}", "tool": "open_merge_request", "args": args, "risk": tools.MUTATING["open_merge_request"]["risk"],
              "status": "awaiting_approval", "evidence": auto["evidence"]}
    run.actions.append(action)
    run.audit.add("agent", "proposed", {"action": action["id"], "tool": action["tool"], "args": args})
    return _view(run)


@app.post("/api/runs/{run_id}/actions/{action_id}/decide")
def decide(run_id: str, action_id: str, d: Decision) -> dict:
    run = _run(run_id)
    action = next((a for a in run.actions if a["id"] == action_id), None)
    if not action:
        raise HTTPException(404, "no such action")
    if action["status"] != "awaiting_approval":
        raise HTTPException(409, f"action already {action['status']}")
    action["status"] = "approved" if d.approve else "rejected"
    action["effect"] = EFFECT[action["tool"]].format(**action["args"]) if d.approve else "Rejected; nothing was changed."
    run.audit.add("human", "approved" if d.approve else "rejected", {"action": action_id, "tool": action["tool"]})
    if d.approve:
        run.audit.add("system", "executed_simulated", {"action": action_id, "tool": action["tool"]})
    return _view(run)


@app.get("/api/eval")
async def evaluation() -> dict:
    if not _eval_cache:
        _eval_cache.update(await asyncio.to_thread(run_eval))
    return _eval_cache

from __future__ import annotations

import os
import secrets
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, evidence, gate
from .engine import Engine
from .gate import ACTIONS
from .scenarios import BY_ID, SCENARIOS
from .venue import Board, seed_log

HERE = Path(__file__).parent
DEPLOY = Path(os.environ.get("DEPLOY_DIR", HERE.parents[1] / "deploy"))
MAX_DRILLS = 100

board = Board()
engine = Engine(board)
drills: OrderedDict[str, dict] = OrderedDict()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await engine.start()
    yield
    await engine.stop()


app = FastAPI(title="Auction-cycle operations board", lifespan=lifespan)


class IncidentBody(BaseModel):
    scenario: str | None = None


class DrillBody(BaseModel):
    scenario: str
    mode: str = Field(default="agent", pattern="^(agent|reckless)$")


class StartBody(BaseModel):
    bypass_gate: bool = False


class Approval(BaseModel):
    approver: str = Field(min_length=2, max_length=60)
    approve: bool


def _need_engine() -> None:
    if not engine.ready:
        raise HTTPException(503, f"Temporal engine unavailable: {engine.error or 'starting'}")


def _drill(drill_id: str) -> dict:
    drill = drills.get(drill_id)
    if not drill:
        raise HTTPException(404, "unknown drill")
    return drill


def _event(drill: dict, who: str, what: str) -> None:
    drill["audit"].append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "who": who, "what": what})


async def _view(drill: dict) -> dict:
    out = {k: drill[k] for k in ("id", "scenario", "title", "mode", "signals", "proposal", "gate", "audit", "crash_at")}
    out["started"] = drill["started"]
    out["run_steps"] = drill["run_steps"]
    progress = await engine.progress(drill) if drill["started"] and engine.ready else None
    out["progress"] = progress
    out["status"] = progress["state"] if progress else ("held" if not drill["gate"]["final"] else "planned")
    out["worker"] = {"state": engine.worker_state, "label": engine.worker_label}
    out["evidence"] = evidence.build(drill, progress, engine.evidence_numbers(drill, progress) if progress else None)
    return out


@app.get("/health")
def health():
    return {"ok": True, "temporal": "up" if engine.ready else "down", "error": engine.error}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/board")
def get_board():
    return board.summary()


@app.post("/api/board/tick")
def tick():
    cycle = board.tick()
    return {"cycle": cycle, **board.summary()}


@app.post("/api/board/incident")
def set_incident(body: IncidentBody):
    if body.scenario is not None and body.scenario not in BY_ID:
        raise HTTPException(404, "unknown scenario")
    board.apply_incident(BY_ID.get(body.scenario) if body.scenario else None)
    return board.summary()


@app.get("/api/seed-log")
def get_seed_log():
    log = seed_log()
    return {"cycles": len(log), "missed": [c["n"] for c in log if c["missed"]], "log": log}


@app.get("/api/scenarios")
def scenarios():
    return [{k: s[k] for k in ("id", "title", "story", "signals", "crash_at")} for s in SCENARIOS]


@app.post("/api/drills")
async def plan_drill(body: DrillBody):
    scenario = BY_ID.get(body.scenario)
    if not scenario:
        raise HTTPException(404, "unknown scenario")
    sig = scenario["signals"]
    proposal = gate.propose(sig, body.mode)
    verdict = gate.review(sig, proposal["steps"])
    drill = {"id": secrets.token_hex(6), "scenario": scenario["id"], "title": scenario["title"], "mode": body.mode,
             "signals": sig, "proposal": proposal, "gate": verdict, "audit": [], "started": False,
             "run_steps": [], "crash_at": scenario["crash_at"] if verdict["final"] else None}
    refused = sum(not v["allowed"] for v in verdict["verdicts"])
    _event(drill, "planner", f"proposed {len(proposal['steps'])} steps ({body.mode})")
    _event(drill, "gate", f"decision {verdict['decision']}; refused {refused}, added {len(verdict['added'])}")
    drills[drill["id"]] = drill
    while len(drills) > MAX_DRILLS:
        drills.popitem(last=False)
    board.apply_incident(scenario)
    return await _view(drill)


@app.get("/api/reference-evidence")
def reference_evidence():
    scenario = BY_ID["site-outage"]
    sig = scenario["signals"]
    steps = gate.review(sig, gate.propose(sig, "agent")["steps"])["final"]
    drill = {"signals": sig, "gate": {"final": steps}}
    result = {"state": "completed", "steps": [{"step": s, "simulated_s": ACTIONS[s][1], "worker": None} for s in steps]}
    numbers = engine.evidence_numbers(drill, {"result": result, "wall_s": None})
    numbers["workers"] = []
    return {"title": scenario["title"], "steps": steps, "evidence": evidence.build(drill, None, numbers)}


@app.get("/api/drills/{drill_id}")
async def get_drill(drill_id: str):
    return await _view(_drill(drill_id))


@app.post("/api/drills/{drill_id}/start")
async def start_drill(drill_id: str, body: StartBody | None = None):
    drill = _drill(drill_id)
    bypass = bool(body and body.bypass_gate)
    steps = drill["proposal"]["steps"] if bypass else drill["gate"]["final"]
    if not steps:
        raise HTTPException(409, "the gate holds this incident; there is no plan to run")
    if drill["started"]:
        raise HTTPException(409, "workflow already started")
    _need_engine()
    drill["run_steps"] = steps
    await engine.start_drill(drill)
    drill["started"] = True
    _event(drill, "operator", f"started workflow drill-{drill_id}" + (" WITHOUT the gate" if bypass else ""))
    return await _view(drill)


@app.post("/api/drills/{drill_id}/approval")
async def approve(drill_id: str, body: Approval):
    drill = _drill(drill_id)
    _need_engine()
    if not drill["started"]:
        raise HTTPException(409, "workflow not started")
    if "cutover_dns" not in drill["run_steps"]:
        raise HTTPException(409, "this plan has no cutover to approve")
    await engine.signal_approval(drill_id, body.approver, body.approve)
    _event(drill, body.approver, "approved the cutover" if body.approve else "rejected the cutover")
    return await _view(drill)


@app.post("/api/worker/kill")
async def kill_worker():
    _need_engine()
    killed = await engine.kill_worker()
    return {"killed": killed, "worker": engine.worker_state}


@app.post("/api/worker/start")
async def start_worker():
    _need_engine()
    started = await engine.start_worker()
    return {"started": started, "worker": engine.worker_state, "label": engine.worker_label}


@app.post("/api/reset")
async def reset():
    board.reset()
    drills.clear()
    if engine.ready:
        await engine.reset()
    return board.summary()


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/files")
def files():
    return {str(p.relative_to(DEPLOY)): p.read_text() for p in sorted(DEPLOY.rglob("*")) if p.is_file()}

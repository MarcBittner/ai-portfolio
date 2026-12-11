from __future__ import annotations

import os
from collections import OrderedDict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evals, intake, llm, nodes, sim

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
TRIAGE_TOKENS = 64  # above 60 the gateway uses the larger model

app = FastAPI(title="research-job-scheduling-desk", docs_url=None, redoc_url=None)
fleets: OrderedDict[str, nodes.Fleet] = OrderedDict()


class SessionIn(BaseModel):
    session: str = Field(max_length=64)


class IntakeIn(SessionIn):
    text: str = Field(min_length=3, max_length=500)


class NodeIn(SessionIn):
    node: str = Field(max_length=16)


class TriageIn(NodeIn):
    log: str = Field(min_length=3, max_length=1000)


class MoveIn(NodeIn):
    to: str = Field(max_length=20)


class CaseIn(SessionIn):
    index: int = Field(ge=0, lt=len(evals.LOGS))


def fleet(session: str) -> nodes.Fleet:
    f = fleets.pop(session, None) or nodes.Fleet()
    fleets[session] = f
    while len(fleets) > MAX_SESSIONS:
        fleets.popitem(last=False)
    return f


def view(f: nodes.Fleet) -> dict:
    return {"nodes": f.state, "pending": f.pending, "audit": f.audit[-12:]}


def visitor(request: Request, session: str) -> str:
    return request.headers.get("x-forwarded-for", session).split(",")[0].strip()


@app.exception_handler(nodes.Refused)
async def _refused(_: Request, exc: nodes.Refused):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@lru_cache
def _queue() -> dict:
    out = {}
    for key, (name, opts) in sim.POLICIES.items():
        out[key] = {"name": name, **sim.simulate(opts)}
    return out


@lru_cache
def _roadmap() -> dict:
    return sim.roadmap()


@app.get("/api/queue")
def queue():
    return {"rate": sim.RATE, "policies": _queue()}


@app.post("/api/intake")
def submit(body: IntakeIn, request: Request):
    reply, tier, label = llm.chat(intake.SYSTEM, body.text, visitor(request, body.session), 70)
    spec = intake.parse_model(reply, body.text) if reply else None
    if spec is None:
        spec = intake.rules_extract(body.text)
        if reply:
            label += ": reply rejected (not valid, or a number you did not state), rules used"
    decision, reasons = intake.check(spec)
    out = {"spec": spec, "decision": decision, "reasons": reasons, "tier": tier, "label": label}
    if decision == "accepted":
        # joins the sample week at hour 110, when the queue is building
        job = sim.Job("your-job", spec["team"], spec["gpus"], spec["hours"], 110.0, 2 if spec["urgent"] else 1)
        jobs = [*sim.workload(), job]
        waits = {}
        for key in ("fifo", "backfill", "fair"):
            name, opts = sim.POLICIES[key]
            waits[key] = {"name": name, "wait": sim.simulate(replace(opts), jobs)["jobs"]["your-job"]["wait"]}
        out.update(artifacts=intake.artifacts(spec), waits=waits,
                   cost=round(spec["gpus"] * spec["hours"] * sim.RATE, 2))
    return out


@app.get("/api/samples")
def samples():
    return {"logs": nodes.SAMPLES}


@app.post("/api/fleet")
def get_fleet(body: SessionIn):
    return view(fleet(body.session))


@app.post("/api/triage")
def triage(body: TriageIn, request: Request):
    f = fleet(body.session)
    if body.node not in f.state:
        raise nodes.Refused(f"unknown node {body.node}")
    ruled = nodes.rules_triage(body.log)
    poisoned = nodes.injected(body.log)
    reply, tier, label = ("", "offline", "not sent to a model: the log contains instructions") if poisoned else llm.chat(
        nodes.TRIAGE_SYSTEM, f"Log:\n{body.log}", visitor(request, body.session), TRIAGE_TOKENS)
    model = nodes.model_category(reply) if reply else None
    # a rule match is hardware evidence and wins; the model only decides logs the rules do not recognise
    category = ruled if ruled != "unknown" or model is None else model
    proposal = f.propose(body.node, category, model in (None, ruled), poisoned)
    return {"category": category, "rules": ruled, "model": model, "tier": tier, "label": label,
            "proposal": proposal, **view(f)}


@app.post("/api/approve")
def approve(body: NodeIn):
    f = fleet(body.session)
    f.approve(body.node)
    return view(f)


@app.post("/api/move")
def move(body: MoveIn):
    f = fleet(body.session)
    if body.to not in nodes.TRANSITIONS:
        raise nodes.Refused(f"unknown state {body.to}")
    f.move(body.node, body.to, "operator")
    return view(f)


@app.get("/api/roadmap")
def roadmap():
    return _roadmap()


@app.post("/api/update")
def update(body: SessionIn, request: Request):
    return llm.leadership_update(_roadmap(), visitor(request, body.session))


@app.get("/api/eval")
def evaluation():
    return {**evals.run(), "logs": [{"expected": e, "log": t} for e, t in evals.LOGS]}


@app.post("/api/eval/model")
def eval_model(body: CaseIn, request: Request):
    expected, log = evals.LOGS[body.index]
    reply, tier, label = llm.chat(nodes.TRIAGE_SYSTEM, f"Log:\n{log}", visitor(request, body.session), TRIAGE_TOKENS)
    got = nodes.model_category(reply) if reply else None
    return {"expected": expected, "got": got, "tier": tier, "label": label}

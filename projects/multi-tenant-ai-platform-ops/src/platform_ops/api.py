from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import __version__, actions, agent, cost, evaluate, evidence, narrate
from .telemetry import GUIDED, SCENARIOS, build

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-tenant-ai-platform-ops", version=__version__)

Seed = Query(0, ge=0, le=99)


class Ref(BaseModel):
    scenario: str
    seed: int = 0


class Decision(BaseModel):
    approve: bool


def _inc(scenario: str, seed: int):
    try:
        return build(scenario, seed)
    except KeyError:
        raise HTTPException(404, "unknown scenario") from None


@lru_cache(maxsize=256)
def _investigate(scenario: str, seed: int) -> dict:
    return agent.investigate(_inc(scenario, seed))


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": k, "title": v, "guided": k in GUIDED} for k, v in SCENARIOS.items()]


@app.get("/api/incidents/{scenario}")
def overview(scenario: str, seed: int = Seed) -> dict:
    inc = _inc(scenario, seed)
    keys = ["success_rate", "p95_provision_s", "node_cpu_util", "kong_5xx_rate", "alert_firing"]
    runs = [{"tenant": t["tenant"], "ok": t["ok"], "trace": t["id"],
             "stuck_at": next((s["step"] for s in t["spans"] if s["status"] == "error"), None)}
            for t in inc.traces]
    return {"scenario": scenario, "seed": seed, "title": SCENARIOS[scenario], "alert": inc.alert,
            "onset": inc.onset, "metrics": {k: inc.metrics[k] for k in keys}, "runs": runs,
            "deploys": inc.deploys, "annotations": inc.annotations}


@app.post("/api/incidents/{scenario}/investigate")
def investigate(scenario: str, seed: int = Seed) -> dict:
    return _investigate(scenario, seed)


@app.get("/api/incidents/{scenario}/evidence/{eid}")
def get_evidence(scenario: str, eid: str, seed: int = Seed) -> dict:
    item = evidence.resolve(_inc(scenario, seed), eid)
    if item is None:
        raise HTTPException(404, "evidence not found")
    return item


@app.post("/api/narrate")
def narrate_ep(ref: Ref, req: Request) -> dict:
    if not 0 <= ref.seed <= 99:
        raise HTTPException(422, "seed out of range")
    return narrate.narrate(_investigate(ref.scenario, ref.seed), _visitor(req))


@app.post("/api/actions")
def propose(ref: Ref) -> dict:
    if not 0 <= ref.seed <= 99:
        raise HTTPException(422, "seed out of range")
    res = _investigate(ref.scenario, ref.seed)
    try:
        return actions.propose(res["action"], ref.scenario, ref.seed)
    except actions.ActionError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/actions/{aid}/decide")
def decide(aid: str, d: Decision) -> dict:
    try:
        return actions.decide(aid, d.approve)
    except actions.ActionError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/audit")
def audit() -> list[dict]:
    return actions.audit()


@app.get("/api/cost")
def cost_view() -> dict:
    return cost.summary()


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_ep() -> dict:
    return _eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"cache-control": "no-cache"})

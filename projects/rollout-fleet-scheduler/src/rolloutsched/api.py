from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, plan, sim

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="rollout-fleet-scheduler", docs_url=None, redoc_url=None)


class Scenario(BaseModel):
    workload: str = Field(default="rl-longtail", max_length=30)
    pressure: str = Field(default="storm", max_length=10)


class AdviseIn(Scenario):
    goal: str = Field(max_length=40)


class NarrateIn(Scenario):
    policy: str = Field(max_length=40)


def _check(workload: str, pressure: str) -> None:
    if workload not in sim.WORKLOADS or pressure not in sim.PREEMPTION:
        raise HTTPException(404, "unknown workload or pressure")


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {
        "workloads": [{"id": k, **v} for k, v in sim.WORKLOADS.items()],
        "pressure": [{"id": k, "preemptions_per_gpu_hour": v} for k, v in sim.PREEMPTION.items()],
        "goals": [{"id": k, "label": v["label"]} for k, v in plan.GOALS.items()],
        "prices": {"spot_usd_per_gpu_hour": sim.SPOT_RATE, "on_demand_usd_per_gpu_hour": sim.ONDEMAND_RATE},
        "model": {"startup_s": sim.STARTUP_S, "max_attempts": sim.MAX_ATTEMPTS, "checkpoint_write_s": sim.CKPT_WRITE_S, "hedge_after_s": sim.HEDGE_AFTER_S, "scale_every_s": sim.SCALE_EVERY_S},
    }


@app.get("/api/compare")
def compare(workload: str = "rl-longtail", pressure: str = "storm"):
    _check(workload, pressure)
    return {"rows": plan.compare(workload, pressure)}


@app.get("/api/run/{policy}")
def run(policy: str, workload: str = "rl-longtail", pressure: str = "storm"):
    _check(workload, pressure)
    if policy not in sim.BY_ID:
        raise HTTPException(404, "unknown policy")
    return plan.run(policy, workload, pressure)


@app.post("/api/advise")
def advise(body: AdviseIn, request: Request):
    _check(body.workload, body.pressure)
    goal = plan.GOALS.get(body.goal)
    if goal is None:
        raise HTTPException(404, "unknown goal")
    rows = plan.compare(body.workload, body.pressure)
    letter, ans = llm.pick(goal["label"], [plan.option_text(r) for r in rows], plan.LETTERS[: len(rows)], _visitor(request))
    verdict = plan.judge(rows, goal, letter)
    opt = plan.best(rows, goal)
    return {
        "goal": goal["label"], "model_pick": letter, "model_raw": ans.text, "tier": ans.tier, "label": ans.label,
        **verdict, "code_pick": opt["letter"] if opt else None,
        "shown": verdict["optimum"] if not verdict["accepted"] else letter,
        "options": [plan.option_text(r) for r in rows],
    }


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    _check(body.workload, body.pressure)
    if body.policy not in sim.BY_ID:
        raise HTTPException(404, "unknown policy")
    return llm.narrate(llm.run_facts(plan.run(body.policy, body.workload, body.pressure)), _visitor(request))

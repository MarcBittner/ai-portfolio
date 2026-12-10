from __future__ import annotations

import os
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm
from .gate import judge_launch
from .pipeline import SCENARIOS, simulate

STATIC = Path(__file__).parent / "static"
MAX_RUNS = 200

app = FastAPI(title="video-render-launch-gate", docs_url=None, redoc_url=None)
runs: OrderedDict[str, dict] = OrderedDict()


class RunIn(BaseModel):
    scenario: str = Field(max_length=20)


class DecideIn(BaseModel):
    run: str = Field(max_length=40)
    action: str = Field(max_length=20)
    approver: str = Field(default="", max_length=60)
    reason: str = Field(default="", max_length=200)


def _get(run_id: str) -> dict:
    if run_id not in runs:
        raise HTTPException(404, "run expired: pick a scenario again")
    return runs[run_id]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{"id": s.id, "title": s.title, "story": s.story} for s in SCENARIOS.values()]


@app.post("/api/run")
def run(body: RunIn):
    if body.scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    platforms = simulate(body.scenario)
    launch = judge_launch(platforms)
    run_id = f"{body.scenario}-{time.time_ns():x}"
    runs[run_id] = {"launch": launch, "audit": []}
    while len(runs) > MAX_RUNS:
        runs.popitem(last=False)
    return {"run": run_id, **launch, "traces": {k: v["trace"] for k, v in platforms.items()},
            "story": SCENARIOS[body.scenario].story}


@app.post("/api/update/{run_id}")
def write_update(run_id: str, request: Request):
    r = _get(run_id)
    if "update" not in r:
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        r["update"] = llm.update(r["launch"], visitor.split(",")[0].strip())
    return r["update"]


@app.post("/api/decide")
def decide(body: DecideIn):
    r = _get(body.run)
    launch = r["launch"]
    if body.action not in ("follow", "launch anyway"):
        raise HTTPException(422, "unknown action")
    if not body.approver.strip():
        raise HTTPException(422, "name the approver")
    if body.action == "launch anyway":
        if launch["hard_gate"]:
            r["audit"].append({"who": body.approver, "what": "override refused", "why": "safety gate cannot be overridden"})
            raise HTTPException(409, "Refused: the safety gate cannot be overridden.")
        if len(body.reason.strip()) < 10:
            raise HTTPException(422, "An override needs a written reason.")
    r["audit"].append({"who": body.approver, "what": body.action, "why": body.reason.strip() or launch["call"]})
    return {"audit": r["audit"]}


@app.get("/api/eval")
def run_eval():
    return evaluate.run()

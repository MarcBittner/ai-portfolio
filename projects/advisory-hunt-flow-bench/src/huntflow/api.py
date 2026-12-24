from collections import OrderedDict
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluate, flow, llm

app = FastAPI(title="Advisory to containment flow bench")
RUNS: OrderedDict[str, dict] = OrderedDict()


class Settings(BaseModel):
    retrieval: Literal["keyword", "vector", "hybrid"] = "hybrid"
    refang: bool = True
    evidence_check: bool = True

    def config(self) -> flow.Config:
        return flow.Config(self.retrieval, self.refang, self.evidence_check)


class RunRequest(Settings):
    text: str = Field(min_length=10, max_length=4000)


class Approval(BaseModel):
    action_id: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/samples")
def samples():
    return data.SAMPLES


@app.post("/api/run")
def run(req: RunRequest):
    analysis = flow.analyse(req.text, req.config())
    trace, events = flow.hunt(analysis)
    actions = flow.containment(analysis, events)
    for a in actions:
        a["state"] = "not blocked" if a.get("noop") else "waiting for approval" if a["needs_approval"] else "applied (simulated)"
    run_id = uuid4().hex[:12]
    RUNS[run_id] = {"analysis": analysis, "hosts": {e["host"] for e in events}, "actions": actions}
    while len(RUNS) > 200:
        RUNS.popitem(last=False)
    return {"run_id": run_id, **analysis, "trace": trace, "events": events, "actions": actions}


def _run(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "This run is gone. Press Run flow again.")
    return RUNS[run_id]


@app.post("/api/run/{run_id}/approve")
def approve(run_id: str, req: Approval):
    action = next((a for a in _run(run_id)["actions"] if a["id"] == req.action_id), None)
    if not action or action["state"] != "waiting for approval":
        raise HTTPException(409, "Nothing is waiting for approval under that id.")
    action["state"] = "approved and applied (simulated)"
    return action


@app.post("/api/run/{run_id}/model/{step}")
def model(run_id: str, step: Literal["calls", "brief"]):
    saved = _run(run_id)
    return llm.propose_calls(saved["analysis"]) if step == "calls" else llm.brief(saved["analysis"], saved["hosts"])


@app.post("/api/gate")
def gate(req: Settings):
    return evaluate.gate(req.config())

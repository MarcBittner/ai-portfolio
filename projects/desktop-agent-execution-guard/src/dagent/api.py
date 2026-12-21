from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from dagent import __version__, electron_audit, runtime, sandbox_plan

app = FastAPI(title="desktop-agent-execution-guard", version=__version__)
STORE = runtime.Store()
STATIC = Path(__file__).parent / "static"


class AuditIn(BaseModel):
    source: str = Field(max_length=20000)


class PlanIn(BaseModel):
    reads: list[str] = []
    writes: list[str] = []
    network: list[str] = []
    children: list[str] = []


class StartIn(BaseModel):
    scenario: str


class ApproveIn(BaseModel):
    approve: bool


def _view(rid: str, run: runtime.Run) -> dict:
    return {"id": rid, "title": runtime.SCENARIOS[run.scenario]["title"], "log": run.log,
            "awaiting_approval": run.pending is not None, "done": bool(run.log) and run.log[-1]["kind"] == "end",
            "audit": runtime.verify(run.log)}


def _get(rid: str) -> runtime.Run:
    if rid not in STORE.runs:
        raise HTTPException(404, "unknown run")
    return STORE.runs[rid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/electron/sample")
def sample() -> dict:
    return {"source": electron_audit.SAMPLE}


@app.post("/api/electron/audit")
def audit(body: AuditIn) -> dict:
    return electron_audit.audit(body.source)


@app.get("/api/sandbox/samples")
def samples() -> dict:
    return sandbox_plan.SAMPLES


@app.post("/api/sandbox/plan")
def plan(body: PlanIn) -> dict:
    return sandbox_plan.plan(body.model_dump())


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {k: v["title"] for k, v in runtime.SCENARIOS.items()}


@app.post("/api/runs")
def start(body: StartIn) -> dict:
    if body.scenario not in runtime.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    rid, run = STORE.start(body.scenario)
    run.advance()
    return _view(rid, run)


@app.post("/api/runs/{rid}/approve")
def approve(rid: str, body: ApproveIn) -> dict:
    run = _get(rid)
    if run.pending is None:
        raise HTTPException(409, "nothing awaiting approval")
    run.advance(approve=body.approve)
    return _view(rid, run)


@app.post("/api/runs/{rid}/tamper")
def tamper(rid: str) -> dict:
    run = _get(rid)
    for e in run.log:
        if e["kind"] in ("deny", "taint"):
            e["kind"] = "result"
            break
    else:
        if len(run.log) > 1:
            run.log[1]["kind"] = "approved"
    return _view(rid, run)

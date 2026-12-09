"""HTTP surface. Visitors pick sample jobs; no visitor-supplied code is ever executed."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evaluate, gate, ledger, llm
from .jobs import BY_ID, JOBS, Job

app = FastAPI(title="ci-failure-repair-agent")
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    job: str
    use_model: bool = True


class ApproveRequest(BaseModel):
    approver: str = Field(max_length=40)


class BadRequest(BaseModel):
    job: str
    kind: str


def _job(job_id: str) -> Job:
    if job_id not in BY_ID:
        raise HTTPException(404, "unknown job")
    return BY_ID[job_id]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model_gateway": llm.enabled()}


@app.get("/api/jobs")
def jobs() -> list[dict]:
    return [{"id": j.id, "title": j.title, "repo": j.repo, "risk": j.risk, "commit": j.commit, "rule": j.rule,
             "log": j.log, "code": j.head, "approvals": agent.APPROVALS[j.risk], "bad": list(j.bad)} for j in JOBS]


@app.post("/api/run")
def run(req: RunRequest, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    result = agent.run(_job(req.job), req.use_model, visitor)
    return {"run_id": ledger.record(result), **result}


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: str, req: ApproveRequest) -> dict:
    if run_id not in ledger.RUNS:
        raise HTTPException(404, "unknown run")
    return ledger.approve(run_id, req.approver)


@app.post("/api/bad-patch")
def bad_patch(req: BadRequest) -> dict:
    job = _job(req.job)
    if req.kind not in job.bad:
        raise HTTPException(404, "unknown patch")
    verdict = gate.judge(job, job.bad[req.kind])
    failed = next((c["check"] for c in verdict["checks"] if not c["ok"]), "")
    ledger.log("gate", "accepted" if verdict["ok"] else "rejected", f"{job.id} planted patch", failed or req.kind)
    return {"code": job.bad[req.kind], **verdict}


@app.get("/api/log")
def evidence_log() -> dict:
    return {"entries": ledger.LOG[-25:], "chain_ok": ledger.chain_ok(ledger.LOG)}


@app.get("/api/health-board")
def health_board() -> dict:
    return ledger.health()


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.summary()


@app.get("/api/eval")
def eval_table() -> dict:
    return _eval()

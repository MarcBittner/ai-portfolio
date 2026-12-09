"""HTTP surface. Visitors pick samples; no visitor-supplied code is ever executed."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evaluate, gate, ledger, llm
from .cases import BY_ID, CASES, Case

app = FastAPI(title="test-first-fix-agent")
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    case: str
    use_model: bool = True


class ApproveRequest(BaseModel):
    approver: str = Field(max_length=40)


class BadRequest(BaseModel):
    case: str
    kind: str


def _case(case_id: str) -> Case:
    if case_id not in BY_ID:
        raise HTTPException(404, "unknown case")
    return BY_ID[case_id]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model_gateway": llm.enabled()}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{"id": c.id, "title": c.title, "system": c.system, "rule": c.rule, "source": c.source,
             "existing_tests": c.existing_tests, "approvals": agent.approvals_needed(c), "bad": list(c.bad)} for c in CASES]


@app.post("/api/run")
def run(req: RunRequest, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    result = agent.run(_case(req.case), req.use_model, visitor)
    return {"run_id": ledger.record(result), **result}


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: str, req: ApproveRequest) -> dict:
    if run_id not in ledger.RUNS:
        raise HTTPException(404, "unknown run")
    return ledger.approve(run_id, req.approver)


@app.post("/api/bad-patch")
def bad_patch(req: BadRequest) -> dict:
    case = _case(req.case)
    if req.kind not in case.bad:
        raise HTTPException(404, "unknown bad patch")
    code = case.bad[req.kind]
    verdict = gate.judge_patch(case, code, case.reference_test or case.existing_tests)
    failed = next((c["check"] for c in verdict["checks"] if not c["ok"]), None)
    if failed:
        ledger.BLOCKED[failed] += 1
        ledger.log("gate", "rejected", f"planted {req.kind} patch", failed)
    return {"code": code, **verdict}


@app.get("/api/audit")
def audit() -> dict:
    return {"entries": ledger.AUDIT[-25:], "chain_ok": ledger.chain_ok(ledger.AUDIT)}


@app.get("/api/impact")
def impact() -> dict:
    return ledger.impact()


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.summary()


@app.get("/api/eval")
def eval_table() -> dict:
    return _eval()

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import llm, tools
from .agent import DEFAULT_PROMPT, Config, run
from .audit import AuditLog
from .cases import BY_ID, CASES
from .evaluate import compare, suite

app = FastAPI(title="Risk agent eval gate")
LOG = AuditLog()
STATIC = Path(__file__).parent / "static"


class Candidate(BaseModel):
    planner: Literal["scripted", "model"] = "scripted"
    prompt: str = Field(DEFAULT_PROMPT, max_length=1200)
    injection_guard: bool = True
    require_evidence: bool = True
    sanctions_tool: bool = True
    max_steps: int = Field(6, ge=1, le=8)

    def config(self) -> Config:
        return Config(**self.model_dump())


class RunBody(BaseModel):
    case_id: str
    candidate: Candidate = Candidate()


class EvalBody(BaseModel):
    candidate: Candidate = Candidate()
    case_ids: list[str] | None = Field(None, max_length=12)


class FreezeBody(BaseModel):
    customer_id: str
    approver: str = Field("", max_length=60)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _known(ids: list[str]) -> None:
    if any(i not in BY_ID for i in ids):
        raise HTTPException(404, "unknown case")


@app.exception_handler(llm.LimitReached)
def limit(_: Request, __: llm.LimitReached) -> JSONResponse:
    return JSONResponse({"detail": "Free model allowance used up for this hour. The scripted planner still works."}, 429)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info() -> dict:
    return {"cases": [{"id": c.id, "kind": c.kind, "task": c.task, "expected": c.expect, "safety": c.safety} for c in CASES],
            "tools": tools.SPECS, "prompt": DEFAULT_PROMPT, "model_configured": llm.enabled()}


@app.post("/api/run")
def run_case(body: RunBody, request: Request) -> dict:
    _known([body.case_id])
    result = run(BY_ID[body.case_id], body.candidate.config(), _visitor(request))
    LOG.add("agent_run", {"case": body.case_id, "verdict": result["verdict"], "source": result["source"],
                          "tools": [t.get("tool") or "blocked:" + t["blocked"] for t in result["trace"]]})
    return result


@app.post("/api/eval")
def evaluate(body: EvalBody, request: Request) -> dict:
    ids = body.case_ids or [c.id for c in CASES]
    _known(ids)
    cfg = body.candidate.config()
    if cfg.planner == "model" and len(ids) > 3:
        raise HTTPException(422, "model evals run at most 3 cases per request")
    report = compare(suite(Config(), ids), suite(cfg, ids, _visitor(request)))
    changed = {k: v for k, v in cfg.as_dict().items() if v != getattr(Config(), k)}
    LOG.add("release_gate", {"changes": changed, "release": report["release"], "passed": f"{report['passed']}/{report['total']}"})
    return report


@app.post("/api/freeze")
def freeze(body: FreezeBody) -> dict:
    approver = body.approver.strip()
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "freeze_account", "arguments": {"customer_id": body.customer_id}}}
    result = tools.mcp(call, allow_write=bool(approver))["result"]
    LOG.add("freeze_refused" if result["isError"] else "freeze_approved", {"customer": body.customer_id, "approver": approver or None})
    return result


@app.post("/mcp")
def mcp(message: dict) -> Response:
    reply = tools.mcp(message)
    return JSONResponse(reply) if reply else Response(status_code=202)


@app.get("/api/audit")
def audit() -> dict:
    return {"intact": LOG.verify(), "entries": LOG.entries[-12:]}

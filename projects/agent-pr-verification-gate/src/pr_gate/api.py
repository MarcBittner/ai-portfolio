from __future__ import annotations

from collections import deque
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import delivery, gates, llm, review
from .evaluate import run as run_eval
from .samples import PR, QUEUE, get

app = FastAPI(title="agent-pr-verification-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"
AUDIT: deque[dict[str, str]] = deque(maxlen=50)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _pr(pid: str) -> PR:
    p = get(pid)
    if not p:
        raise HTTPException(404, f"unknown pull request {pid}")
    return p


class RunReq(BaseModel):
    use_llm: bool = True
    cap_usd: float = Field(5.0, ge=0, le=100)
    spent_usd: float = Field(0.0, ge=0, le=1000)


class DecideReq(BaseModel):
    approve: bool
    reason: str = Field(min_length=3, max_length=200)


class RecordReq(BaseModel):
    use_llm: bool = True
    review_factor: float = Field(1.0, ge=0.25, le=3.0)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/queue")
def queue() -> list[dict[str, Any]]:
    return [{"id": p.id, "title": p.title, "team": p.team, "agent": p.agent, "lane": gates.decide(p)["lane"]} for p in QUEUE]


@app.post("/api/prs/{pid}/run")
def run_pr(pid: str, req: RunReq, request: Request) -> dict[str, Any]:
    p = _pr(pid)
    decision = gates.decide(p)
    suites = gates.select(p)
    route = gates.route_model(p, decision, req.spent_usd, req.cap_usd)
    tier = route["tier"] if req.use_llm else "none"
    rv = review.review(p, decision, tier, _visitor(request))
    if not req.use_llm:
        rv["source"] = "offline rules (model switched off)"
    return {"id": p.id, "title": p.title, "files": [asdict(x) for x in p.files], "decision": decision,
            "suites": [{"name": s, "minutes": gates.SUITES[s][0], "run": s in suites} for s in gates.SUITES],
            "ci": gates.ci_cost(suites), "ci_all": gates.ci_cost(list(gates.SUITES)), "route": route, "review": rv}


@app.post("/api/prs/{pid}/decide")
def decide(pid: str, req: DecideReq) -> dict[str, Any]:
    lane = gates.decide(_pr(pid))["lane"]
    if lane == "BLOCK" and req.approve:
        raise HTTPException(409, "a blocked change cannot be approved; it has to be changed")
    if lane == "AUTO_MERGE":
        raise HTTPException(409, "this change needs no approval")
    AUDIT.appendleft({"id": pid, "outcome": "approved" if req.approve else "sent back", "reason": req.reason})
    return {"audit": list(AUDIT)}


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return run_eval()


@app.get("/api/delivery")
def delivery_view(review_factor: float = 1.0) -> dict[str, Any]:
    return delivery.report(min(max(review_factor, 0.25), 3.0))


@app.post("/api/record")
def record(req: RecordReq, request: Request) -> dict[str, Any]:
    return delivery.record(_visitor(request), req.use_llm, req.review_factor)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

import asyncio
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from iamreach import __version__, llm, narrate, samples
from iamreach import review as reviewer
from iamreach.evaluate import run_eval

app = FastAPI(title="terraform-iam-reach-review", version=__version__)
STATIC = Path(__file__).parent / "static"
REVIEWS: OrderedDict[str, reviewer.Review] = OrderedDict()
MAX_REVIEWS = 60
MAX_BODY = 300_000
_lock = threading.Lock()


class SampleRequest(BaseModel):
    scenario: str
    seed: int = Field(default=0, ge=0, le=2)


class PlanRequest(BaseModel):
    plan: dict
    live: dict | None = None


class Decision(BaseModel):
    approver: str = Field(min_length=2, max_length=60)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "plan too large for the demo (300 KB)"}, status_code=413)
    return await call_next(request)


def _keep(rev: reviewer.Review) -> dict:
    with _lock:
        REVIEWS[rev.id] = rev
        while len(REVIEWS) > MAX_REVIEWS:
            REVIEWS.popitem(last=False)
    return _view(rev)


def _get(review_id: str) -> reviewer.Review:
    rev = REVIEWS.get(review_id)
    if not rev:
        raise HTTPException(404, "no such review")
    return rev


def _view(rev: reviewer.Review) -> dict:
    return {"id": rev.id, "title": rev.title, "changed": rev.changed, "services": rev.services, "findings": rev.findings, "gaps": rev.gaps,
            "verdict": rev.verdict, "action": rev.action, "notes": rev.notes, "narration": rev.narration, "evidence": rev.evidence,
            "audit": rev.audit.entries, "audit_intact": rev.audit.verify()}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {"scenarios": [{"id": k, "title": t, "blurb": b, "guided": k in samples.GUIDED} for k, (_, t, b) in samples.SCENARIOS.items()]}


@app.get("/api/scenarios/{scenario}/input")
def scenario_input(scenario: str) -> dict:
    if scenario not in samples.SCENARIOS:
        raise HTTPException(404, "no such scenario")
    plan, live = samples.generate(scenario)
    return {"plan": plan, "live": live}


@app.post("/api/reviews")
def create_review(req: SampleRequest) -> dict:
    if req.scenario not in samples.SCENARIOS:
        raise HTTPException(422, f"scenario must be one of {', '.join(samples.SCENARIOS)}")
    plan, live = samples.generate(req.scenario, req.seed)
    return _keep(reviewer.review(plan, live, uuid.uuid4().hex[:10], samples.SCENARIOS[req.scenario][1]))


@app.post("/api/reviews/plan")
def review_plan(req: PlanRequest) -> dict:
    try:
        rev = reviewer.review(req.plan, req.live, uuid.uuid4().hex[:10])
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"could not read that plan: {str(exc)[:160]}") from exc
    return _keep(rev)


@app.post("/api/reviews/{review_id}/narrate")
async def narrate_review(review_id: str, request: Request) -> dict:
    rev = _get(review_id)
    if rev.narration is None:
        visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        rev.narration = await asyncio.to_thread(narrate.narrate, rev, visitor)
        rev.audit.add("reviewer", "comment_written", {"source": rev.narration["source"], "tier": rev.narration["tier"]})
    return {"narration": rev.narration}


@app.post("/api/reviews/{review_id}/approve")
def approve(review_id: str, d: Decision) -> dict:
    rev = _get(review_id)
    status = rev.action["status"]
    if status == "blocked":
        raise HTTPException(409, "a critical finding cannot be approved: change the Terraform, then review again")
    if status == "waiting_for_access":
        raise HTTPException(409, "nobody can approve what was not read: grant the missing access, then review again")
    if status != "awaiting_approval":
        raise HTTPException(409, f"nothing to approve ({status.replace('_', ' ')})")
    rev.action["status"] = "approved"
    rev.audit.add(d.approver, "approved", {"findings": [f["capability"] for f in rev.findings]})
    return _view(rev)


@app.get("/api/eval")
def evaluation() -> dict:
    return run_eval()

from __future__ import annotations

import asyncio
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from iacreview import __version__, llm, narrate, review, sim
from iacreview.evaluate import run_eval

app = FastAPI(title="pulumi-preview-risk-reviewer", version=__version__)
STATIC = Path(__file__).parent / "static"
REVIEWS: OrderedDict[str, review.Review] = OrderedDict()
MAX_REVIEWS = 40
_lock = threading.Lock()
_eval_cache: dict = {}


class ReviewRequest(BaseModel):
    scenario: str
    seed: int = Field(default=0, ge=0, le=2)


class Decision(BaseModel):
    approve: bool
    acknowledged: list[str] = []


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _get(review_id: str) -> review.Review:
    rev = REVIEWS.get(review_id)
    if not rev:
        raise HTTPException(404, "no such review")
    return rev


def _view(rev: review.Review) -> dict:
    ctx = rev.ctx
    return {"id": rev.id, "scenario": ctx["scenario"], "seed": ctx["seed"], "title": ctx["title"], "stack": ctx["stack"], "cluster": ctx["cluster"],
            "steps": [{k: s[k] for k in ("op", "type", "name", "urn", "diff")} for s in ctx["steps"]], **review.view_text(ctx),
            "metrics": {k: ctx["metrics"][k] for k in ("intake_p95", "need_now", "need_next", "queue_lag_p99_s", "slo_lag_s")},
            "findings": rev.findings, "verdict": rev.verdict, "action": rev.action, "narration": rev.narration,
            "audit": rev.audit.entries, "audit_intact": rev.audit.verify(), "evidence_ids": list(rev.evidence)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {"scenarios": [{"id": s, "title": sim.TITLES[s], "guided": s in sim.GUIDED, "blurb": sim.BLURB.get(s, "")} for s in sim.SCENARIOS],
            "gateway": llm.configured()}


@app.post("/api/reviews")
def create_review(req: ReviewRequest) -> dict:
    if req.scenario not in sim.SCENARIOS:
        raise HTTPException(422, f"scenario must be one of {', '.join(sim.SCENARIOS)}")
    rev = review.review(sim.generate(req.scenario, req.seed), uuid.uuid4().hex[:10])
    with _lock:
        REVIEWS[rev.id] = rev
        while len(REVIEWS) > MAX_REVIEWS:
            REVIEWS.popitem(last=False)
    return _view(rev)


@app.get("/api/reviews/{review_id}")
def get_review(review_id: str) -> dict:
    return _view(_get(review_id))


@app.get("/api/reviews/{review_id}/evidence/{eid}")
def evidence(review_id: str, eid: str) -> dict:
    rev = _get(review_id)
    if eid not in rev.evidence:
        raise HTTPException(404, "no such evidence")
    return rev.evidence[eid]


@app.post("/api/reviews/{review_id}/narrate")
async def narrate_review(review_id: str, request: Request) -> dict:
    rev = _get(review_id)
    if rev.narration is None:
        rev.narration = await asyncio.to_thread(narrate.narrate, rev, _visitor(request))
        rev.audit.add("reviewer", "comment_written", {"source": rev.narration["source"], "tier": rev.narration["tier"]})
    return {"narration": rev.narration}


@app.post("/api/reviews/{review_id}/decide")
def decide(review_id: str, d: Decision) -> dict:
    rev = _get(review_id)
    action = rev.action
    if action["status"] in ("applied", "rejected"):
        raise HTTPException(409, f"already {action['status']}")
    if action["status"] == "blocked":
        if d.approve:
            raise HTTPException(409, "blocked by a critical finding: change the program, then review again")
        action["status"] = "rejected"
        rev.audit.add("human", "rejected", {"stack": action["stack"]})
        return _view(rev)
    if not d.approve:
        action["status"] = "rejected"
        action["effect"] = "Rejected; nothing was changed."
        rev.audit.add("human", "rejected", {"stack": action["stack"]})
        return _view(rev)
    missing = [c for c in action["conditions"] if c not in d.acknowledged]
    if missing:
        raise HTTPException(422, f"acknowledge every condition first: {', '.join(missing)}")
    n = len(rev.ctx["steps"])
    action["status"] = "applied"
    action["effect"] = f"Simulated: pulumi up --stack {action['stack']} --yes ({n} resource change{'s' if n != 1 else ''}). Nothing was applied anywhere."
    rev.audit.add("human", "approved", {"stack": action["stack"], "acknowledged": sorted(d.acknowledged)})
    rev.audit.add("system", "applied_simulated", {"stack": action["stack"], "changes": n})
    return _view(rev)


@app.get("/api/eval")
async def evaluation() -> dict:
    if not _eval_cache:
        _eval_cache.update(await asyncio.to_thread(run_eval))
    return _eval_cache

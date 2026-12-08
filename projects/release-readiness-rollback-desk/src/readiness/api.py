from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import burn, delivery, evaluate, gate, gitops, llm
from .data import RELEASES, SERVICE

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="release-readiness-rollback-desk", docs_url=None, redoc_url=None)


class ReleaseIn(BaseModel):
    release: str
    plan: str | None = Field(default=None, max_length=2000)


class ShipIn(ReleaseIn):
    approver: str = Field(default="", max_length=60)
    customer_window: str = Field(default="", max_length=80)


def _release(body: ReleaseIn) -> dict:
    if body.release not in RELEASES:
        raise HTTPException(404, "unknown release")
    r = copy.deepcopy(RELEASES[body.release])
    if body.plan is not None:
        r["evidence"]["rollback_plan"] = body.plan
    return r


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 8000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases():
    return {"service": SERVICE, "releases": [{k: r[k] for k in ("id", "title", "blurb", "sha", "target")} for r in RELEASES.values()]}


@app.post("/api/readiness")
def readiness(body: ReleaseIn):
    r = _release(body)
    return {**gate.assess(r), "release": r["id"], "rollback_plan": r["evidence"]["rollback_plan"], "manifests": gitops.manifests(r)}


@app.post("/api/review-plan")
def review_plan(body: ReleaseIn, request: Request):
    plan = _release(body)["evidence"]["rollback_plan"]
    return llm.review(plan, gate.review_plan(plan), _visitor(request))


@app.post("/api/ship")
def ship(body: ShipIn):
    r = _release(body)
    ready = gate.assess(r)
    if ready["verdict"] != "GO":
        raise HTTPException(409, f"refused: readiness is NO-GO ({ready['failed']} open item(s))")
    if not body.approver.strip():
        raise HTTPException(409, "refused: a named release owner must approve")
    out = burn.rollout(r)
    audit = [f"{body.approver.strip()} approved {r['sha']} (plan {hashlib.sha256(r['evidence']['rollback_plan'].encode()).hexdigest()[:8]})",
             f"canary started at {burn.STEPS[0][1]}%"]
    diff = ""
    if out["decision"] == "promote":
        audit.append("promoted to 100%")
    else:
        diff = gitops.revert_diff(r)
        audit.append(f"canary aborted at minute {out['stopped_at']}: traffic back to the old version")
        if out["decision"] == "rollback":
            audit.append("revert commit proposed to the GitOps repo; Argo CD syncs it")
        elif body.customer_window.strip():
            audit.append(f"customer window recorded ({body.customer_window.strip()}): revert bundle released to their operator")
        else:
            audit.append("revert bundle prepared and held: no customer change window recorded")
    return {**out, "audit": audit, "revert_diff": diff, "facts": facts(r, out)}


def facts(r: dict, out: dict) -> str:
    head = f"Release {r['sha']} of {SERVICE}, target {r['target']}."
    if out["decision"] == "promote":
        return f"{head} It passed readiness and the canary and now serves all traffic. No action is needed from you."
    t = out["trip"]
    tail = ("We have returned traffic to the previous version." if out["decision"] == "rollback"
            else "The new version is stopped and the revert waits for your change window.")
    return (f"{head} We stopped the rollout at minute {t['minute']} with {t['weight']}% of traffic on it because "
            f"the share of {t['label'].lower()} fell below target. {tail}")


@app.post("/api/update")
def update(body: ShipIn, request: Request):
    r = _release(body)
    if gate.assess(r)["verdict"] != "GO":
        raise HTTPException(409, "nothing was shipped")
    return llm.update(facts(r, burn.rollout(r)), _visitor(request))


@app.get("/api/delivery")
def delivery_report():
    return delivery.report()


@app.get("/api/eval")
def run_eval():
    return evaluate.run()

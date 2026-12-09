from __future__ import annotations

import hashlib
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, policy, render, rollout
from .samples import SAMPLES
from .spec import DEFAULTS, Spec, merge, read_request

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="selfserve-stateful-db-platform", docs_url=None, redoc_url=None)
AUDIT: list[dict] = []
AUDIT_KEEP = 50


class RequestIn(BaseModel):
    text: str = Field(min_length=3, max_length=600)
    use_model: bool = True


class SpecIn(BaseModel):
    spec: dict
    fault: str = "none"


class ApplyIn(SpecIn):
    plan_id: str
    approver: str = Field(default="", max_length=60)


def _visitor(request: Request) -> str:
    raw = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return raw.split(",")[0].strip()


def _spec(raw: dict) -> Spec:
    wanted = {k: v for k, v in raw.items() if k in DEFAULTS}
    spec, rows = merge(wanted, {})
    bad = [r["field"] for r in rows if r["field"] in wanted and r["source"] != "request"]
    if bad:
        raise HTTPException(422, f"invalid spec fields: {', '.join(bad)}")
    return spec


def _plan(spec: Spec, fault: str) -> dict:
    if fault not in rollout.FAULTS:
        raise HTTPException(422, "unknown fault")
    findings = policy.check(spec)
    return {"spec": spec.to_dict(), "findings": findings, "blocked": policy.blocked(findings), "monthly_usd": policy.monthly_usd(spec),
            "capacity_qps": round(policy.capacity_qps(spec)), **render.artefacts(spec, bad_memory_limit=fault == "bad-memory-limit")}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": SAMPLES, "faults": rollout.FAULTS}


@app.post("/api/propose")
def propose(body: RequestIn, request: Request) -> dict:
    model = (llm.extract(body.text, _visitor(request)) if body.use_model
             else {"fields": {}, "tier": "rules", "label": "rules only", "raw": ""})
    spec, rows = merge(read_request(body.text), model["fields"])
    return {"rows": rows, "model": {k: model[k] for k in ("tier", "label", "raw")}, **_plan(spec, "none")}


@app.post("/api/plan")
def plan(body: SpecIn) -> dict:
    return _plan(_spec(body.spec), body.fault)


@app.post("/api/apply")
def apply(body: ApplyIn) -> dict:
    spec = _spec(body.spec)
    p = _plan(spec, body.fault)
    if p["blocked"]:
        raise HTTPException(409, "blocked by platform policy: " + ", ".join(f["rule"] for f in p["findings"] if f["level"] == "block"))
    if body.plan_id != p["plan_id"]:
        raise HTTPException(409, "plan changed since it was reviewed; review it again")
    if spec.env == "prod" and not body.approver.strip():
        raise HTTPException(403, "production needs a named approver")
    result = rollout.run(spec, body.fault)
    diagnosis = rollout.diagnose(result["events"]) if result["status"] != "succeeded" else None
    prev = AUDIT[-1]["hash"] if AUDIT else "genesis"
    entry = {"at": time.strftime("%H:%M:%SZ", time.gmtime()), "cluster": spec.name, "plan_id": p["plan_id"],
             "approver": body.approver.strip() or "auto (non-prod)", "outcome": result["status"], "prev": prev}
    entry["hash"] = hashlib.sha256(repr(sorted(entry.items())).encode()).hexdigest()[:12]
    AUDIT.append(entry)
    del AUDIT[:-AUDIT_KEEP]
    return {**result, "diagnosis": diagnosis, "audit": AUDIT[-5:]}


@app.post("/api/explain")
def explain(body: ApplyIn, request: Request) -> dict:
    spec = _spec(body.spec)
    if body.fault not in rollout.FAULTS:
        raise HTTPException(422, "unknown fault")
    result = rollout.run(spec, body.fault)
    if result["status"] == "succeeded":
        raise HTTPException(409, "nothing to explain: the rollout succeeded")
    return llm.explain(rollout.diagnose(result["events"]), result["status"], _visitor(request))


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

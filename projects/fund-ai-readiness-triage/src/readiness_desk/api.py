"""FastAPI service over three fictional firms. Steering decisions are kept in memory."""

from collections import deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from readiness_desk import __version__, assess, evalrun, firms, llm, roadmap, triage, vendors

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="fund-ai-readiness-triage", version=__version__)
AUDIT: deque = deque(maxlen=50)


class Profile(BaseModel):
    answers: dict[str, int] = Field(max_length=20)


class TriageReq(Profile):
    memo: str = Field(min_length=16, max_length=1500)
    model: bool = True


class PlanReq(TriageReq):
    cases: list[dict] = Field(default_factory=list, max_length=12)


class Decision(PlanReq):
    case_id: str = Field(max_length=6)
    decision: str = Field(pattern="^(approve|park)$")
    reason: str = Field(default="", max_length=300)


class VendorReq(BaseModel):
    terms: str = Field(min_length=10, max_length=2000)
    model: bool = True


def current_cases(req: PlanReq) -> tuple[list[dict], str]:
    """Rebuild from the memo, keeping only raises: a client cannot lower a rule's risk reading."""
    reply = {"cases": [{**c, "n": i} for i, c in enumerate(req.cases, 1)]} if req.cases else None
    gaps = assess.assess(req.answers)
    return triage.triage(req.memo, gaps["missing"], reply)[0], gaps["stage"]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/firms")
def list_firms():
    return {"questions": [{"dim": d, "id": q, "text": t} for d, q, t in firms.QUESTIONS],
            "firms": firms.FIRMS}


@app.post("/api/assess")
def run_assess(req: Profile):
    out = assess.assess(req.answers)
    return {**out, "missing_text": [assess.CONTROLS[c][1] for c in out["missing"]]}


@app.post("/api/triage")
def run_triage(req: TriageReq, x_visitor_id: str = Header(default="")):
    gaps = assess.assess(req.answers)["missing"]
    reply, model = None, {"ran": False, "note": "model not asked"}
    if req.model:
        try:
            reply, tier, label = llm.read_memo(req.memo, x_visitor_id)
            model = {"ran": True, "tier": tier, "label": label}
        except llm.GatewayUnavailable as e:
            model["note"] = f"model unavailable ({e}); rules only"
    cases, rejected = triage.triage(req.memo, gaps, reply)
    return {"cases": cases, "rejected": rejected, "model": model}


@app.post("/api/roadmap")
def run_roadmap(req: PlanReq, x_visitor_id: str = Header(default="")):
    cases, stage = current_cases(req)
    plan = roadmap.build(cases)
    rules = roadmap.rules_memo(plan, stage)
    out = {**plan, "memo": rules, "source": "rules", "status": "written by code"}
    if req.model:
        try:
            m = llm.write_ask(plan, x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(memo=f"{rules} {m['text']}", source="model",
                           status="figures written by code; the closing request is the model's, "
                                  "checked to contain no numbers or promises")
    return out


@app.post("/api/decide")
def decide(req: Decision):
    cases, _ = current_cases(req)
    case = next((c for c in cases if c["id"] == req.case_id), None)
    if case is None:
        raise HTTPException(404, "unknown use case")
    approve = req.decision == "approve"
    if approve and case["lane"] == "NOT_NOW":
        raise HTTPException(409, "refused: software acting alone cannot be approved here")
    override = approve and case["lane"] in ("CONTROLS_FIRST", "ASK_FIRST")
    if override and len(req.reason.strip()) < 10:
        raise HTTPException(409, f"{case['lane'].replace('_', ' ').lower()}: approving needs a written "
                                 "reason (10 characters or more)")
    entry = {"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "case": case["id"],
             "title": case["title"], "decision": req.decision, "lane": case["lane"],
             "override": override, "reason": req.reason.strip()}
    AUDIT.appendleft(entry)
    return entry


@app.get("/api/audit")
def audit():
    return list(AUDIT)


@app.get("/api/vendors")
def list_vendors():
    return vendors.VENDORS


@app.post("/api/vendors/review")
def review_vendor(req: VendorReq, x_visitor_id: str = Header(default="")):
    reply, model = None, {"ran": False, "note": "model not asked"}
    if req.model:
        try:
            reply, tier, label = llm.read_terms(req.terms, x_visitor_id)
            model = {"ran": True, "tier": tier, "label": label}
        except llm.GatewayUnavailable as e:
            model["note"] = f"model unavailable ({e}); rules only"
    return {**vendors.review(req.terms, reply), "model": model}


@app.get("/api/eval")
def eval_report():
    return evalrun.rules_eval()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

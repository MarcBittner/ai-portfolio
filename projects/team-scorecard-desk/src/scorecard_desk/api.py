"""FastAPI service over the synthetic team. Decisions are kept in memory."""

from collections import deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from scorecard_desk import __version__, catalog, changes, evalrun, gate, llm, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="team-scorecard-desk", version=__version__)
AUDIT: deque = deque(maxlen=50)


class ReviewReq(BaseModel):
    model: bool = True


class Decision(BaseModel):
    decision: str = Field(pattern="^(approve|send_back)$")
    reason: str = Field(default="", max_length=300)


class PlanReq(BaseModel):
    selected: list[str] = Field(max_length=20)
    model: bool = False


def get_pr(pid: str) -> dict:
    if pid not in changes.BY_ID:
        raise HTTPException(404, "unknown change")
    return changes.BY_ID[pid]


def public(pr: dict) -> dict:
    return {k: pr[k] for k in ("id", "service", "title", "diff")}


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/team")
def team():
    cards = catalog.scorecards()
    return {"services": cards, "silver_or_better": catalog.silver_or_better(cards),
            "capacity": plan.capacity()}


@app.get("/api/changes")
def list_changes():
    return [public(p) for p in changes.PRS]


@app.post("/api/changes/{pid}/review")
def review(pid: str, req: ReviewReq, x_visitor_id: str = Header(default="")):
    pr = get_pr(pid)
    findings = gate.rule_findings(pr["diff"])
    model = {"ran": False, "note": "model not asked", "rejected": []}
    if req.model:
        try:
            r = llm.review(pr, x_visitor_id)
            findings = findings + r["findings"]
            model = {"ran": True, "tier": r["tier"], "label": r["label"], "rejected": r["rejected"],
                     "note": f"{len(r['findings'])} finding(s) kept"}
        except llm.GatewayUnavailable as e:
            model["note"] = f"model unavailable ({e}); rules only"
    v = gate.verdict(findings, pr["service"])
    if not model["ran"] and v["gate"] == "OK_TO_APPROVE":
        v.update(gate="HUMAN_REVIEW", reason="no second reader ran, so a person has to read it")
    return {"findings": findings, "model": model, **v}


@app.post("/api/changes/{pid}/decide")
def decide(pid: str, req: Decision):
    pr = get_pr(pid)
    # Only the rule findings are recomputed here: the client cannot clear them.
    v = gate.verdict(gate.rule_findings(pr["diff"]), pr["service"])
    if req.decision == "approve" and v["gate"] != "OK_TO_APPROVE" and len(req.reason.strip()) < 10:
        raise HTTPException(409, f"gate says {v['gate']}: approving needs a written reason "
                                 "(10 characters or more)")
    entry = {"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "pr": pid, "decision": req.decision,
             "gate": v["gate"], "override": req.decision == "approve" and v["gate"] != "OK_TO_APPROVE",
             "reason": req.reason.strip()}
    AUDIT.appendleft(entry)
    return entry


@app.get("/api/audit")
def audit():
    return list(AUDIT)


@app.get("/api/plan")
def plan_items():
    items = [{k: i[k] for k in ("id", "title", "weeks", "kind", "customer")} for i in plan.ITEMS]
    return {"items": items, "pm_ask": plan.PM_ASK, "proposed": plan.PROPOSED}


@app.post("/api/plan")
def evaluate(req: PlanReq, x_visitor_id: str = Header(default="")):
    unknown = [i for i in req.selected if i not in plan.BY_ID]
    if unknown:
        raise HTTPException(422, f"unknown item {unknown[0]}")
    ev = plan.evaluate(req.selected)
    rules = plan.rules_note(ev)
    out = {**ev, "note": rules, "source": "rules", "status": "written by code"}
    if req.model:
        try:
            m = llm.note(rules, ev, x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(note=m["text"], source="model",
                           status="model wording, numbers and item ids checked against the plan")
    return out


@app.get("/api/eval")
def eval_report():
    return evalrun.rules_eval()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

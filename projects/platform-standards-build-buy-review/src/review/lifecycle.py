from __future__ import annotations

from pydantic import BaseModel, Field

GATES = (
    ("eval_pass", "Offline evaluation meets the agreed threshold on the held-out set"),
    ("regression_checked", "No regression on the previous version's critical cases"),
    ("phi_redaction", "Personal and health data are redacted before prompts, logs and training"),
    ("rollback_ready", "Rollback to the previous version tested in the last 30 days"),
    ("owner_named", "A named owner and an on-call route exist"),
    ("monitoring", "Drift, latency and cost alerts are wired to the owner"),
    ("human_review", "A human reviews outputs that affect a resident or a customer decision"),
)
BLOCKING = {"phi_redaction", "rollback_ready", "human_review"}

SAMPLES = {
    "ready": {"model": "care-note summariser v4", "stage": "production", "checks": {g: True for g, _ in GATES}, "eval_score": 0.91, "eval_threshold": 0.85},
    "held": {"model": "intake triage classifier v2", "stage": "production", "checks": {**{g: True for g, _ in GATES}, "phi_redaction": False, "monitoring": False}, "eval_score": 0.88, "eval_threshold": 0.85},
}


class Candidate(BaseModel):
    model: str = Field(min_length=1, max_length=80)
    stage: str = Field(default="production", pattern="^(staging|production)$")
    checks: dict[str, bool]
    eval_score: float = Field(ge=0, le=1)
    eval_threshold: float = Field(default=0.85, ge=0, le=1)


def gate(c: Candidate) -> dict:
    checks = {g: bool(c.checks.get(g, False)) for g, _ in GATES}
    checks["eval_pass"] = checks["eval_pass"] and c.eval_score >= c.eval_threshold
    rows = [{"id": g, "text": t, "passed": checks[g], "blocking": g in BLOCKING} for g, t in GATES]
    failed = [r for r in rows if not r["passed"]]
    blockers = [r for r in failed if r["blocking"] or r["id"] == "eval_pass" or c.stage == "production" and r["id"] == "regression_checked"]
    if not failed:
        verdict, why = "promote", "Every gate passed."
    elif blockers:
        verdict, why = "hold", "Blocked by: " + "; ".join(r["text"] for r in blockers)
    else:
        verdict, why = "promote-with-conditions", "Promote, and close before the next release: " + "; ".join(r["text"] for r in failed)
    return {"model": c.model, "stage": c.stage, "verdict": verdict, "reason": why, "gates": rows, "eval": {"score": c.eval_score, "threshold": c.eval_threshold}}

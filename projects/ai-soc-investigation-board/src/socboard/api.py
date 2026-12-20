from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, cost, data, evaluate, llm, reliability, review, second_opinion

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="AI-SOC investigation board")


class Threshold(BaseModel):
    threshold: float = Field(default=0.6, ge=0, le=1)


class Cost(Threshold):
    per_day: int = Field(default=10000, ge=1, le=10_000_000)
    routed: bool = True


class Reliability(BaseModel):
    scenario: str
    mitigation: str = "none"


class Review(BaseModel):
    alert_id: str
    verdict: str
    analyst: str = Field(default="", max_length=60)
    note: str = Field(default="", max_length=200)


def alert_or_404(alert_id: str) -> dict:
    if alert_id not in data.BY_ID:
        raise HTTPException(404, "no such alert")
    return data.BY_ID[alert_id]


def restores_slo() -> bool:
    return all(reliability.evaluate(k, v["fix"] or "none")["alert"] == "none" for k, v in reliability.SCENARIOS.items())


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/queue")
def queue(threshold: float = 0.6):
    out = []
    for r in evaluate.run_all():
        out.append({"id": r["alert_id"], "title": r["title"], "verdict": r["verdict"], "confidence": r["confidence"], "route": agent.decide(r, threshold)})
    return {"threshold": threshold, "alerts": out}


@app.get("/api/investigate/{alert_id}")
def investigate(alert_id: str, threshold: float = 0.6):
    alert = alert_or_404(alert_id)
    result = agent.investigate(alert)
    return {**result, "title": alert["title"], "route": agent.decide(result, threshold)}


@app.post("/api/second-opinion/{alert_id}")
def opinion(alert_id: str, request: Request):
    alert = alert_or_404(alert_id)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return second_opinion.ask(alert, agent.investigate(alert), visitor=visitor)


@app.post("/api/review")
def post_review(body: Review):
    alert = alert_or_404(body.alert_id)
    if body.verdict not in ("malicious", "benign"):
        raise HTTPException(422, "verdict must be malicious or benign")
    if not body.analyst.strip():
        raise HTTPException(422, "a named analyst has to sign the determination")
    out = review.record(alert["id"], agent.investigate(alert)["verdict"], body.verdict, body.analyst.strip(), body.note)
    out["note"] = "Override stored; it becomes a new evaluation case and a model-change request." if out["entry"]["overridden"] else "Determination confirmed by a person."
    return out


@app.get("/api/review-log")
def review_log():
    return review.summary()


@app.get("/api/eval")
def eval_sweep():
    return {"rows": evaluate.sweep(), "alerts": len(data.ALERTS), "note": "Labels come from the scenario that generated each alert."}


@app.post("/api/reliability")
def reliability_view(body: Reliability):
    if body.scenario not in reliability.SCENARIOS or body.mitigation not in reliability.MITIGATIONS:
        raise HTTPException(422, "unknown scenario or mitigation")
    return reliability.evaluate(body.scenario, body.mitigation)


@app.post("/api/readiness")
def readiness(body: Threshold):
    rows = evaluate.at(body.threshold)
    c = cost.report(body.threshold, 10000)
    checks = [
        ("SLO defined with an error budget", True, reliability.evaluate("healthy")["slo"]),
        ("Burn-rate alerts page and ticket", True, f"page at {reliability.PAGE_BURN}x, ticket at {reliability.TICKET_BURN}x"),
        ("Runbook for each known failure", all(s["runbook"] for s in reliability.SCENARIOS.values()), f"{len(reliability.SCENARIOS)} failure modes"),
        ("Every failure mode has a mitigation that restores the SLO", restores_slo(), "checked live"),
        ("No threat auto-closed wrongly at this threshold", rows["missed_threats"] == 0, f"{rows['missed_threats']} missed"),
        ("Analyst overrides feed evaluation", True, f"{review.summary()['overrides']} overrides stored this session"),
        ("Cost per investigation inside budget", c["within_budget"], f"${c['per_investigation']} vs ${c['budget']}"),
    ]
    return {"threshold": body.threshold, "checks": [{"check": a, "pass": b, "detail": d} for a, b, d in checks], "ready": all(b for _, b, _ in checks)}


@app.post("/api/cost")
def cost_view(body: Cost):
    return cost.report(body.threshold, body.per_day, body.routed)

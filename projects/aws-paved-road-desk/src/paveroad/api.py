from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import audit, pipeline, rules, scaffold, slo
from .samples import SAMPLES, plan_for

app = FastAPI(title="AWS paved road desk")


class PlanIn(BaseModel):
    plan: dict


class ApproveIn(PlanIn):
    approver: str = Field("", max_length=80)


class AskIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


def _checked(plan: dict) -> dict:
    if len(str(plan)) > 50_000:
        raise HTTPException(413, "plan too large for this demo")
    try:
        return {**rules.review(plan), "diff": rules.render(plan)}
    except rules.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict:
    return {k: {"title": v["title"], "plan": plan_for(k)} for k, v in SAMPLES.items()}


@app.post("/api/review")
def review(body: PlanIn) -> dict:
    result = _checked(body.plan)
    audit.record("pipeline", f"plan reviewed: {result['verdict']}", body.plan)
    return result


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    result = _checked(body.plan)
    who = body.approver.strip()
    if result["verdict"] == "blocked":
        audit.record(who or "?", "approval refused: blocked by checks", body.plan)
        return {"approved": False, "why": "The checks failed, so there is nothing to approve.", **result}
    if not who or "claude" in who.lower() or "bot" in who.lower() or "assistant" in who.lower():
        audit.record(who or "?", "approval refused: approver is not a person", body.plan)
        return {"approved": False, "why": "A named person has to approve; the assistant cannot.", **result}
    audit.record(who, "approved", body.plan)
    return {"approved": True, "why": f"Approved by {who}.", **result}


@app.get("/api/audit")
def get_audit() -> dict:
    return {"log": audit.LOG[-15:], "intact": audit.intact(audit.LOG)}


@app.get("/api/pipeline/{commit}")
def run_pipeline(commit: str) -> dict:
    try:
        return pipeline.run(commit)
    except KeyError as exc:
        raise HTTPException(404, "unknown commit") from exc


@app.get("/api/slo/scenarios")
def slo_scenarios() -> dict:
    return slo.SCENARIOS


@app.get("/api/slo/{scenario}")
def slo_eval(scenario: str) -> dict:
    if scenario not in slo.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return slo.evaluate(scenario)


@app.post("/api/scaffold")
def make_service(body: AskIn) -> dict:
    spec = scaffold.read_request(body.text)
    try:
        return scaffold.render(spec)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

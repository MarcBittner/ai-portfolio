import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data, rules

app = FastAPI(title="Work Order cloud usage report")
STATIC = Path(__file__).parent / "static"


class Changes(BaseModel):
    tag_fixes: dict[str, dict[str, str]] = Field(default_factory=dict, max_length=50)
    moves: dict[str, str] = Field(default_factory=dict, max_length=50)
    plan: str = Field("", max_length=200_000)


def build(changes: Changes) -> dict:
    known = {r["id"] for r in data.RESOURCES}
    envs = {f"{c} {lv}" for c in ("AWS", "Azure") for lv in rules.LEVELS}
    if not set(changes.tag_fixes) | set(changes.moves) <= known or not set(changes.moves.values()) <= envs:
        raise HTTPException(422, "Unknown resource or environment.")
    try:
        plan = json.loads(changes.plan) if changes.plan.strip() else data.SAMPLE_PLAN
        findings = rules.check_plan(plan)
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, f"Plan not checked. {exc}") from exc
    rows = rules.resources(changes.tag_fixes, changes.moves)
    return {
        "month": data.MONTH,
        "day": data.DAYS_ELAPSED,
        "days": data.DAYS_IN_MONTH,
        "work_orders": data.WORK_ORDERS,
        "usage": rules.usage(rows),
        "reservations": rules.reservations(rows),
        "tagging": rules.tagging(rows),
        "placement": rules.placement(rows),
        "findings": findings,
        "tag_patch": rules.tag_patch(changes.tag_fixes) if changes.tag_fixes else "",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample-plan")
def sample_plan():
    return data.SAMPLE_PLAN


@app.post("/api/state")
def state(changes: Changes):
    return build(changes)


@app.post("/api/report.md", response_class=PlainTextResponse)
def report(changes: Changes):
    return rules.report_markdown(build(changes))


@app.post("/api/poam.csv", response_class=PlainTextResponse)
def poam(changes: Changes):
    return rules.poam_csv(build(changes)["findings"])

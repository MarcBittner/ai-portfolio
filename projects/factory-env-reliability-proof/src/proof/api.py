from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, measure, report
from .world import BY_ID, COMMITMENTS, MONTHS

HERE = Path(__file__).parent
app = FastAPI(title="Factory environment reliability proof")


class Conditions(BaseModel):
    month: str
    extra_outage_min: int = Field(default=0, ge=0, le=1440)
    restore_test_age_days: int | None = Field(default=None, ge=0, le=3650)


def _month(body: Conditions) -> dict:
    if body.month not in BY_ID:
        raise HTTPException(404, "unknown month")
    month = dict(BY_ID[body.month])
    if body.extra_outage_min:
        month["events"] = month["events"] + [{
            "day": 28, "minutes": body.extra_outage_min, "failing_probes": ["us-east", "us-west", "eu-west"],
            "what": "Extra outage you added", "announced_maintenance": False}]
    if body.restore_test_age_days is not None:
        month["restore"] = {**month["restore"], "age_days": body.restore_test_age_days}
    return month


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/months")
def months():
    return {"commitments": COMMITMENTS,
            "months": [{"id": m["id"], "title": m["title"], "story": m["story"],
                        "restore_test_age_days": m["restore"]["age_days"]} for m in MONTHS]}


@app.post("/api/scorecard")
def scorecard(body: Conditions):
    return measure.scorecard(_month(body))


@app.post("/api/summary")
def summary(body: Conditions, request: Request):
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]
    return report.summary(measure.facts(_month(body)), visitor)


@app.get("/api/eval")
def eval_report():
    return evaluate.run()

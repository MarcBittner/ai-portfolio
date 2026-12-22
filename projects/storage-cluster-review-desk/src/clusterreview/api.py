from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data, export, llm, report, review

app = FastAPI(title="storage-cluster-review-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
PER_NIGHT = Query(default=4, ge=1, le=64)


class ReportReq(BaseModel):
    per_night: int = Field(default=4, ge=1, le=64)
    use_model: bool = False


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/api/review")
def get_review(per_night: int = PER_NIGHT) -> dict[str, Any]:
    signals = [f | {"escalation": review.escalation(f)} for f in review.signals()]
    return {
        "as_of": data.AS_OF.isoformat(), "clusters": review.overview(per_night), "signals": signals,
        "sla": review.sla(), "action_plans": review.action_plans(),
    }


@app.get("/api/patching")
def patching(per_night: int = PER_NIGHT) -> dict[str, Any]:
    plan = review.patch_plan(per_night)
    books = {r["cluster"]: review.runbook(r["cluster"], per_night) for r in plan["rows"] if r["severity"] == "critical"}
    return plan | {"smallest_passing_wave": review.smallest_passing_wave(), "runbooks": books}


@app.post("/api/report")
def post_report(r: ReportReq, request: Request) -> dict[str, Any]:
    visitor = request.client.host if request.client else ""
    return report.build(r.per_night, r.use_model, visitor)


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return export.metrics()


@app.get("/alert-rules.yml", response_class=PlainTextResponse)
def alert_rules() -> str:
    return export.alert_rules()


@app.get("/grafana-dashboard.json")
def grafana_dashboard() -> dict[str, Any]:
    return export.dashboard()

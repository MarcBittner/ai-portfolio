import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .data import BY_ID, SERVICES
from .render import change_record, queries, settings_yaml
from .scenarios import leaked, log_tests, mask, replay
from .standards import FIXES, apply_fixes, run_checks

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Monitoring configuration rollout gate")
Fixes = Annotated[list[str] | None, Query()]


class LogLine(BaseModel):
    line: str = Field(max_length=500)
    fixes: list[str] = []


def _evaluate(service_id, fixes):
    svc = BY_ID.get(service_id)
    if svc is None:
        raise HTTPException(404, "unknown service")
    unknown = [f for f in fixes if f not in FIXES]
    if unknown:
        raise HTTPException(422, f"unknown fix: {', '.join(unknown)}")
    cfg = apply_fixes(svc, fixes)
    checks = run_checks(svc, cfg)
    problems = replay(svc, cfg)
    logs = log_tests(svc, cfg)
    ready = all(x["passed"] for x in [*checks, *problems, *logs])
    return svc, cfg, checks, problems, logs, ready


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/services")
def services():
    out = []
    for svc in SERVICES:
        _, _, checks, _, _, ready = _evaluate(svc["id"], [])
        out.append({"id": svc["id"], "team": svc["team"], "tier": svc["tier"], "ready": ready,
                    "findings": sum(not c["passed"] for c in checks)})
    return out


@app.get("/api/services/{service_id}")
def service(service_id: str, fix: Fixes = None):
    svc, cfg, checks, problems, logs, ready = _evaluate(service_id, fix or [])
    return {"requirements": {k: v for k, v in svc.items() if k != "draft"}, "ready": ready, "checks": checks,
            "problems": problems, "log_tests": logs, "yaml": settings_yaml(svc, cfg), "queries": queries(svc)}


@app.post("/api/services/{service_id}/mask")
def mask_line(service_id: str, body: LogLine):
    svc, cfg, *_ = _evaluate(service_id, body.fixes)
    stored = mask(body.line, cfg["masking"])
    return {"stored": stored, "leaked": leaked(stored, svc["data_classes"])}


@app.get("/api/services/{service_id}/change-record", response_class=PlainTextResponse)
def record(service_id: str, fix: Fixes = None):
    svc, cfg, checks, problems, logs, ready = _evaluate(service_id, fix or [])
    if not ready:
        raise HTTPException(409, "blocked: checks or test scenarios are failing")
    return change_record(svc, cfg, checks, problems, logs)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import artifacts, canary
from .services import SERVICES, STEPS, Service

WEB = Path(__file__).parent / "web"
app = FastAPI(title="AWS cutover SLO gate")


class Step(BaseModel):
    service: str
    weight: int
    fixed: bool = False


def _service(key: str) -> Service:
    if key not in SERVICES:
        raise HTTPException(404, "unknown service")
    return SERVICES[key]


@lru_cache(maxsize=64)
def _run(service: str, weight: int, fixed: bool) -> dict:
    return canary.run(SERVICES[service], weight, fixed)


def _result(step: Step) -> dict:
    _service(step.service)
    if step.weight not in STEPS:
        raise HTTPException(422, f"weight must be one of {list(STEPS)}")
    return _run(step.service, step.weight, step.fixed)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


@app.get("/api/services")
def services() -> list[dict]:
    return [
        {"key": s.key, "name": s.name, "used_by": s.used_by, "availability_slo": s.availability_slo,
         "latency_ms": s.latency_ms, "latency_slo": s.latency_slo, "budget_left": 1 - s.budget_used_before,
         "fix_label": s.fault.fix_label if s.fault else None}
        for s in SERVICES.values()
    ]


@app.post("/api/canary")
def run_canary(step: Step) -> dict:
    result = _result(step)
    return result | {"terraform": artifacts.terraform_change(step.service, step.weight),
                     "rules": artifacts.prometheus_rules(SERVICES[step.service])}


@app.post("/api/postmortem", response_class=PlainTextResponse)
def post_incident(step: Step) -> str:
    try:
        return artifacts.postmortem(_result(step))
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return artifacts.metrics()

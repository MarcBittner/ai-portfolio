from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import drift, pipeline, rollout
from .estate import IDS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="terraform-compliance-rollout-desk", docs_url=None, redoc_url=None)


class PipelineIn(BaseModel):
    active: list[str] = Field(default_factory=list, max_length=10)


class FixIn(PipelineIn):
    id: str = Field(max_length=200)


class ReleaseIn(PipelineIn):
    strategy: str = Field(max_length=20)
    scenario: str = Field(max_length=20)


@app.exception_handler(drift.DriftError)
@app.exception_handler(rollout.RolloutError)
@app.exception_handler(pipeline.FixError)
async def _bad(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/estate")
def estate() -> dict:
    info = pipeline.estate_info()
    info["strategies"] = rollout.STRATEGIES
    info["scenarios"] = {k: v["label"] for k, v in rollout.SCENARIOS.items()}
    return info


@app.post("/api/pipeline")
def run_pipeline(body: PipelineIn) -> dict:
    return pipeline.run(body.active)


@app.post("/api/fix")
def apply_fix(body: FixIn) -> dict:
    return pipeline.fix(body.active, body.id)


@app.post("/api/release")
def run_release(body: ReleaseIn) -> dict:
    check = pipeline.run(body.active)
    if not check["gate"]["passed"]:
        return {
            "blocked": True,
            "gate": check["gate"],
            "stages": check["stages"],
            "message": f"CI/CD gate blocked the deploy: {check['gate']['reason']}. Fix the findings above, then release.",
        }
    result = rollout.run(body.strategy, body.scenario)
    result["blocked"] = False
    result["gate"] = check["gate"]
    return result


@app.get("/api/default-active")
def default_active() -> dict:
    return {"active": IDS}

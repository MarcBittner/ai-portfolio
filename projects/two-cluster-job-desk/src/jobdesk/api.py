from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain

app = FastAPI(title="Two cluster job desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Job(BaseModel):
    name: str = Field("forecast-ensemble", pattern=r"^[a-z][a-z0-9-]{0,38}[a-z0-9]$")
    kind: Literal["simulation", "training", "serving", "batch"] = "simulation"
    target: Literal["auto", "slurm", "kubernetes"] = "auto"
    cpu_cores: int = Field(768, ge=1, le=4000)
    gpus: int = Field(0, ge=0, le=64)
    run_hours: float = Field(3, ge=0.1, le=240)
    runs_per_month: int = Field(120, ge=1, le=3000)
    deadline_hours: float = Field(5, ge=0.1, le=720)
    shared_data_tb: float = Field(40, ge=0, le=2000)
    coupled: bool = True
    spot: bool = False
    checkpoints: bool = False
    data_class: Literal["public", "internal", "restricted"] = "internal"
    public_endpoint: bool = False
    monthly_budget: int = Field(8000, ge=0, le=10_000_000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/plan")
def make_plan(job: Job):
    j = job.model_dump()
    p = domain.plan(j)
    return {"plan": p, "findings": domain.findings(j, p), "files": domain.files(j, p)}


@app.get("/api/runbook")
def runbook(kind: Literal["reclaim", "gpu", "disk"], platform: Literal["slurm", "kubernetes"]):
    return domain.runbook(kind, platform)

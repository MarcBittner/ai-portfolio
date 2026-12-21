from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import landing, samples, standards

app = FastAPI(title="landing-zone-iac-standards-desk")
STATIC = Path(__file__).parent / "static"


class PlanRequest(BaseModel):
    cloud: str = "aws"
    product: str = "payments"
    regions: list[str] = Field(default_factory=lambda: ["us-east-1"], max_length=3)
    envs: list[str] = Field(default_factory=lambda: ["prod", "staging", "dev"], max_length=4)
    base_cidr: str = "10.64.0.0/16"


class LintRequest(BaseModel):
    source: str = Field(max_length=20000)
    root: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text()


@app.get("/api/domains")
def domains() -> dict:
    return samples.scan()


@app.post("/api/plan")
def plan(req: PlanRequest) -> dict:
    try:
        return landing.plan(req.cloud, req.product, req.regions, req.envs, req.base_cidr)
    except landing.PlanError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/lint")
def lint(req: LintRequest) -> dict:
    return standards.report(req.source, req.root)


@app.get("/api/samples")
def sample_sources() -> dict:
    return {"bad": samples.BAD_MODULE, "good": samples.GOOD_MODULE}

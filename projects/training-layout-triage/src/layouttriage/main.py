from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import layout, samples
from .triage import triage

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Training Layout and Hang Triage", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class JobIn(BaseModel):
    params_b: float = Field(gt=0, le=100000)
    layers: int = Field(ge=1, le=2000)
    hidden: int = Field(ge=64, le=100000)
    tokens: int = Field(ge=1, le=10_000_000)
    batch: int = Field(ge=1, le=4096)
    expert_share: float = Field(ge=0, le=0.99)
    experts: int = Field(ge=0, le=4096)
    gpus: int = Field(ge=1, le=100000)
    per_node: int = Field(ge=1, le=16)
    gpu_gib: float = Field(gt=0, le=1000)
    checkpointing: bool = True


class LogIn(BaseModel):
    log: str = Field(max_length=200_000)
    world: int | None = Field(default=None, ge=1, le=20000)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/layouts")
def api_layouts(job: JobIn):
    try:
        found = layout.layouts(layout.Job(**job.model_dump()))
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return {"tried": len(found), "fitting": sum(r["fits"] for r in found), "rows": found[:12]}


@app.get("/api/samples")
def api_samples():
    return samples.build()


@app.post("/api/triage")
def api_triage(body: LogIn):
    try:
        return triage(body.log, body.world)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from handover import core

app = FastAPI(title="gpu-cluster-handover-desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    results: str = Field(max_length=40_000)
    jobs: str = Field(default="", max_length=3_000)
    nccl_floor: float = Field(default=320, gt=0, le=100_000)
    read_floor: float = Field(default=40, ge=0, le=100_000)
    rate: float = Field(default=20, ge=0, le=100_000)
    days: float = Field(default=3, ge=0, le=3_650)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/api/sample")
def sample(repaired: bool = False):
    return {"results": core.sample(repaired), "jobs": core.SAMPLE_JOBS}


@app.post("/api/check")
def check(run: Run):
    try:
        return core.evaluate(run.results, run.jobs, run.nccl_floor, run.read_floor, run.rate, run.days)
    except core.InputError as e:
        raise HTTPException(422, str(e)) from None

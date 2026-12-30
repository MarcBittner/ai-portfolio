from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from gpu_accept import checks

app = FastAPI(title="gpu-node-acceptance")
PAGE = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    platform: str = "b200"
    fabric: str = "infiniband"
    results: str = Field(max_length=20_000)
    nccl_floor: float | None = Field(default=None, gt=0, le=10_000)
    read_floor: float | None = Field(default=None, gt=0, le=10_000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/api/setup")
def setup():
    return {"platforms": checks.PLATFORMS, "sample": checks.SAMPLE, "read_floor": checks.READ_FLOOR}


@app.post("/api/check")
def check(run: Run):
    try:
        return checks.evaluate(run.platform, run.fabric, run.results, run.nccl_floor, run.read_floor)
    except checks.InputError as e:
        raise HTTPException(422, str(e)) from None

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import checks, samples

app = FastAPI(title="k8s-release-pipeline-gate")
STATIC = Path(__file__).parent / "static"


class ReviewRequest(BaseModel):
    ci: str = Field(max_length=20000)
    values: str = Field(max_length=20000)
    terraform: str = Field(max_length=20000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text()


@app.get("/api/samples")
def sample_sources() -> dict:
    return {
        "bad": {"ci": samples.BAD_CI, "values": samples.BAD_VALUES, "terraform": samples.BAD_TF},
        "good": {"ci": samples.GOOD_CI, "values": samples.GOOD_VALUES, "terraform": samples.GOOD_TF},
    }


@app.post("/api/review")
def review(req: ReviewRequest) -> dict:
    return checks.review(req.ci, req.values, req.terraform)

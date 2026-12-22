from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import review, sample
from .estate import MAX_BYTES, InputError

STATIC = Path(__file__).parent / "static"
Mode = Literal["required", "advisory", "off"]


class ReviewRequest(BaseModel):
    modes: dict[str, Mode] = {}
    days_per_month: float = Field(12, ge=1, le=200)


class CheckRequest(BaseModel):
    kind: Literal["plan", "pipeline"]
    text: str = Field(max_length=MAX_BYTES)
    modes: dict[str, Mode] = {}


app = FastAPI(title="Azure platform practice review")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    return sample.SAMPLES


@app.post("/api/review")
def post_review(body: ReviewRequest):
    return review.review(sample.TEAMS, body.modes, body.days_per_month)


@app.post("/api/check")
def post_check(body: CheckRequest):
    try:
        return review.gate(body.kind, body.text, body.modes)
    except InputError as exc:
        raise HTTPException(422, str(exc)) from exc

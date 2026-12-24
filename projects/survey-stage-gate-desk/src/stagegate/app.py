from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Survey stage-gate desk")


class Decision(BaseModel):
    call: str
    reason: str = Field("", max_length=600)
    to: str | None = None


class Review(BaseModel):
    decisions: dict[str, Decision] = Field(default_factory=dict, max_length=10)


class Trial(BaseModel):
    workstream: str
    targets: dict[str, float] = Field(max_length=10)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/portfolio")
def portfolio():
    return gate.portfolio()


@app.post("/api/trial")
def trial(body: Trial):
    workstream = gate.BY_ID.get(body.workstream)
    if not workstream or not all(0 <= v <= 1 for v in body.targets.values()):
        raise HTTPException(422, "Unknown workstream or a target outside 0 to 100.")
    return gate.evaluate(workstream, body.targets)


@app.post("/api/review")
def review(body: Review):
    try:
        return gate.review({k: v.model_dump() for k, v in body.decisions.items()})
    except gate.Refused as e:
        raise HTTPException(422, str(e)) from e

from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .checks import run_checks
from .drawing import from_dxf, to_dxf
from .report import design_report, review_record
from .review import findings_for, score
from .tasks import BY_ID, TASKS

app = FastAPI(title="floorplan-review-portal")
STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 200_000
Side = Literal["a", "b"]


class Rating(BaseModel):
    fit: int = Field(ge=1, le=5)
    code: int = Field(ge=1, le=5)
    completeness: int = Field(ge=1, le=5)
    usability: Literal["usable as is", "usable with edits", "not usable"]


class Review(BaseModel):
    ratings: dict[Side, Rating]
    first_preference: Side
    preferred: Side
    summary: str = Field(min_length=20, max_length=1500)
    triage: dict[str, Literal["major", "minor", "false_alarm"]]


def task_or_404(task_id: str):
    if task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    return BY_ID[task_id]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/tasks")
def tasks():
    return [{"id": t.id, "title": t.title, "prompt": t.prompt} for t in TASKS]


@app.get("/api/tasks/{task_id}/drawings")
def drawings(task_id: str):
    t = task_or_404(task_id)
    return {s: asdict(from_dxf(to_dxf(getattr(t, s)))) for s in ("a", "b")}


@app.get("/api/tasks/{task_id}/checks")
def checks(task_id: str):
    t = task_or_404(task_id)
    return {s: findings_for(t, s) for s in ("a", "b")}


@app.get("/api/tasks/{task_id}/solutions/{side}.dxf")
def dxf(task_id: str, side: Side):
    t = task_or_404(task_id)
    return Response(to_dxf(getattr(t, side)), media_type="application/dxf",
                    headers={"Content-Disposition": f'attachment; filename="{task_id}-{side}.dxf"'})


@app.get("/api/tasks/{task_id}/solutions/{side}.pdf")
def pdf(task_id: str, side: Side):
    return Response(design_report(task_or_404(task_id), side), media_type="application/pdf")


def complete(review: Review):
    if set(review.ratings) != {"a", "b"}:
        raise HTTPException(422, "rate both solutions")


@app.post("/api/tasks/{task_id}/review")
def submit(task_id: str, review: Review):
    complete(review)
    return score(task_or_404(task_id), review.preferred, review.triage)


@app.post("/api/tasks/{task_id}/review.pdf")
def submit_pdf(task_id: str, review: Review):
    complete(review)
    t = task_or_404(task_id)
    result = score(t, review.preferred, review.triage)
    return Response(review_record(t, review.model_dump(), result), media_type="application/pdf")


@app.post("/api/tasks/{task_id}/check-dxf")
async def check_upload(task_id: str, request: Request):
    t = task_or_404(task_id)
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_UPLOAD:
            raise HTTPException(413, "file too large")
    try:
        sol = from_dxf(body.decode("utf-8", "replace"))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"rooms": len(sol.rooms), "findings": run_checks(sol, t)}

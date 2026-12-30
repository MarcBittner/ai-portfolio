from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, gate

app = FastAPI(title="Autonomy model release gate", docs_url=None, redoc_url=None)


class Limits(BaseModel):
    max_drop_points: float = Field(1.0, ge=0, le=20)
    min_events: int = Field(100, ge=1, le=100_000)


class Run(Limits):
    candidate: str = "night"
    computer: str = "newer"
    precision: str = "fp16"
    budget_ms: float = Field(60, ge=1, le=1000)
    phantom_limit_percent: float = Field(10, ge=0, le=500)


class Check(Limits):
    csv: str = Field(max_length=20_000)


@app.exception_handler(RequestValidationError)
def invalid(_request, error: RequestValidationError):
    first = error.errors()[0]
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg']}"}, status_code=422)


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/choices")
def choices():
    return {
        "candidates": {k: v["name"] for k, v in data.CANDIDATES.items()},
        "computers": {k: v["name"] for k, v in data.COMPUTERS.items()},
        "precisions": {k: v["name"] for k, v in data.PRECISIONS.items()},
    }


@app.post("/api/run")
def run(body: Run):
    for field, known in (("candidate", data.CANDIDATES), ("computer", data.COMPUTERS), ("precision", data.PRECISIONS)):
        if getattr(body, field) not in known:
            raise HTTPException(422, f"{field}: choose one of {', '.join(known)}.")
    return gate.run(body.candidate, body.computer, body.precision, body.max_drop_points / 100, body.min_events,
                    body.budget_ms, body.phantom_limit_percent / 100)


@app.post("/api/check")
def check(body: Check):
    try:
        return {"slices": gate.check_csv(body.csv, body.max_drop_points / 100, body.min_events)}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error

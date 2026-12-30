from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import RISKS, SAMPLES
from .engine import assess

STATIC = Path(__file__).parent / "static"
MONEY = Field(ge=0, le=1e11, allow_inf_nan=False)


class Line(BaseModel):
    name: str = Field(max_length=60)
    kind: Literal["recurring", "project", "staffing", "resale"]
    revenue: float = MONEY
    gross_margin: float = Field(ge=-100, le=100, allow_inf_nan=False)


class AddBack(BaseModel):
    label: str = Field(max_length=80)
    amount: float = MONEY
    evidence: bool


class Company(BaseModel):
    lines: list[Line] = Field(min_length=1, max_length=12)
    top_customers: list[float] = Field(max_length=10)
    reported_ebitda: float = Field(ge=-1e11, le=1e11, allow_inf_nan=False)
    add_backs: list[AddBack] = Field(max_length=12)
    risks: list[str] = Field(max_length=12)


app = FastAPI(title="IT services deal readiness", docs_url=None, redoc_url=None)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES, "risks": {k: v[0] for k, v in RISKS.items()}}


@app.post("/api/assess")
def run(company: Company):
    try:
        return assess(company.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e

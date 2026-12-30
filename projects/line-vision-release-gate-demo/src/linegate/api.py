from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data, gate

PAGE = Path(__file__).parent / "static" / "index.html"
MAX_CSV = 700_000

app = FastAPI(title="Line vision release gate", docs_url=None, redoc_url=None)


class Settings(BaseModel):
    threshold: float = Field(0.5, ge=0.05, le=0.95)
    budget_ms: float = Field(25.0, gt=0, le=1000)
    max_drop: float = Field(0.05, ge=0, le=0.5)
    escape_cost: float = Field(40.0, ge=0, le=100_000)
    reject_cost: float = Field(2.0, ge=0, le=100_000)


class Run(Settings):
    model: Literal["v2", "v3"] = "v2"
    precision: Literal["fp32", "fp16", "int8"] = "fp16"


class Upload(Settings):
    csv: str = Field(max_length=MAX_CSV)


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/run")
def run(req: Run) -> dict:
    settings = req.model_dump(exclude={"model", "precision"})
    return gate.compare(data.results("v1", "fp16"), data.results(req.model, req.precision), **settings)


@app.post("/api/upload")
def upload(req: Upload) -> dict:
    try:
        current, candidate = gate.parse_csv(req.csv)
        return gate.compare(current, candidate, **req.model_dump(exclude={"csv"}))
    except ValueError as err:
        raise HTTPException(422, str(err)) from None


@app.get("/api/sample.csv", response_class=PlainTextResponse)
def sample() -> str:
    lines = [",".join(gate.COLUMNS)]
    for name, model in (("current", "v1"), ("candidate", "v2")):
        for r in data.results(model, "fp16")[:1500]:
            row = {**r, "model": name}
            lines.append(",".join(str(row[c]) for c in gate.COLUMNS))
    return "\n".join(lines) + "\n"

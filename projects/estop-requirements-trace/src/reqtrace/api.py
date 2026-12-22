from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .analysis import impact, lint, matrix, to_csv, trade_study

app = FastAPI(title="E-stop requirements trace")
PAGE = Path(__file__).with_name("index.html")


class Change(BaseModel):
    heartbeat_ms: int = Field(100, ge=10, le=2000)
    missed_limit: int = Field(4, ge=1, le=20)
    reset_needs_release: bool = True
    verify_mac: bool = True
    low_battery_pct: int = Field(15, ge=0, le=50)


class Study(BaseModel):
    loss_pct: float = Field(5, ge=0, le=60)
    budget_ms: int = Field(500, ge=50, le=5000)


class Draft(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text()


@app.get("/api/matrix")
def get_matrix() -> dict:
    return matrix()


@app.get("/api/matrix.csv", response_class=PlainTextResponse)
def get_csv() -> PlainTextResponse:
    return PlainTextResponse(to_csv(matrix()), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=trace.csv"})


@app.post("/api/impact")
def post_impact(change: Change) -> dict:
    return impact(change.model_dump())


@app.post("/api/trade-study")
def post_study(study: Study) -> dict:
    return trade_study(study.loss_pct, study.budget_ms)


@app.post("/api/lint")
def post_lint(draft: Draft) -> dict:
    return {"findings": lint(draft.text)}

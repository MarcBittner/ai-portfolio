import json
import pickle
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import build, review

if not (build.ARTIFACTS / "models.pkl").exists():
    build.main()
REPORT = json.loads((build.ARTIFACTS / "report.json").read_text())
MODELS = pickle.loads((build.ARTIFACTS / "models.pkl").read_bytes())
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()

app = FastAPI(title="Loan PD challenger review")


class Application(BaseModel):
    bureau_score: float | None = Field(None, ge=300, le=850)
    monthly_income: float = Field(3200, ge=0)
    dti: float = Field(0.34, ge=0, le=2)
    revolving_util: float = Field(0.45, ge=0, le=1)
    inquiries_6m: int = Field(1, ge=0, le=30)
    avg_balance: float = Field(700, ge=0)
    nsf_90d: int = Field(0, ge=0, le=30)
    income_volatility: float = Field(0.2, ge=0, le=1)
    loan_amount: float = Field(4000, ge=500, le=12000)
    term_months: int = Field(24, ge=6, le=60)


def candidate(name: str) -> str:
    if name not in REPORT["models"] or name == "champion":
        raise HTTPException(404, "unknown challenger")
    return name


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/api/report")
def report():
    return REPORT


@app.get("/api/gate/{name}")
def gate(name: str):
    return review.gate(REPORT, candidate(name))


@app.get("/api/shadow/{name}")
def shadow(name: str):
    return review.shadow(REPORT, MODELS, candidate(name))


@app.get("/api/memo/{name}", response_class=PlainTextResponse)
def memo(name: str):
    return review.memo(REPORT, candidate(name))


@app.post("/api/score")
def score(a: Application):
    values = a.model_dump()
    values["thin_file"] = int(a.bureau_score is None)
    return review.score(REPORT, MODELS, values)

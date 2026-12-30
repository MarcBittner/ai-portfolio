from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .cases import CASES

STATIC = Path(__file__).parent / "static"
CaseId = Literal["late", "spoil", "churn", "hold", "claim", "breakdown"]

app = FastAPI(title="Use-case value desk", docs_url=None, redoc_url=None, openapi_url=None)


class Run(BaseModel):
    case: CaseId
    share: float = Field(0.1, ge=0.01, le=0.5)
    leaky: bool = False


class Brief(Run):
    brief: dict[str, str] = Field(default_factory=dict, max_length=6)


class After(BaseModel):
    case: CaseId
    share: float = Field(0.1, ge=0.01, le=0.5)
    used: float = Field(ge=0, le=1)
    held: float = Field(ge=0, le=1)


def recorded(case_id: str) -> None:
    if CASES[case_id]["labels"] == "none":
        raise HTTPException(409, "No past outcomes are recorded, so there is no backtest.")


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/cases")
def cases():
    ranked = engine.rank()
    return {"ranked": ranked, "sql": engine.RANK_SQL,
            "briefs": {r["id"]: engine.example_brief(r["id"]) for r in ranked}}


@app.post("/api/backtest")
def backtest(run: Run):
    recorded(run.case)
    return engine.backtest(run.case, run.share, run.leaky)


@app.post("/api/brief")
def brief(body: Brief):
    short = {k: v[:400] for k, v in body.brief.items()}
    return engine.check_brief(body.case, short, body.share, body.leaky)


@app.post("/api/after")
def after(body: After):
    recorded(body.case)
    return engine.after_launch(body.case, body.share, body.used, body.held)

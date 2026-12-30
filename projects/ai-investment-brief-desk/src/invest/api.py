from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from invest import data, model

app = FastAPI(title="AI investment brief desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).with_name("static") / "index.html"


class Idea(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    name: str = Field(min_length=1, max_length=60)
    track: Literal["efficiency", "growth"]
    volume: float = Field(ge=0, le=1e9)
    unit: float = Field(ge=0, le=10_000)
    share: float = Field(ge=0, le=100)
    build: float = Field(ge=1, le=1e8)
    run: float = Field(ge=0, le=1e8)
    months: int = Field(ge=1, le=24)
    feasibility: int = Field(ge=1, le=5)
    risk: int = Field(ge=1, le=5)
    data: int = Field(ge=1, le=5)
    users: str = Field(default="a first user group", max_length=60)


class Assumptions(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    adoption: int = Field(default=70, ge=0, le=100)
    discount: int = Field(default=12, ge=0, le=50)
    w_value: int = Field(default=40, ge=0, le=100)
    w_feasibility: int = Field(default=25, ge=0, le=100)
    w_risk: int = Field(default=15, ge=0, le=100)
    w_data: int = Field(default=20, ge=0, le=100)


class Ask(BaseModel):
    ideas: list[Idea] = Field(min_length=1, max_length=20)
    assumptions: Assumptions = Assumptions()


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text()


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    return {"ideas": data.IDEAS, "assumptions": model.DEFAULTS}


@app.post("/api/assess")
def assess(ask: Ask) -> dict:
    return model.assess([i.model_dump() for i in ask.ideas], ask.assumptions.model_dump())

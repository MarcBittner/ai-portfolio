from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .brief import build_plan
from .review import review
from .samples import BRIEF, CODE

app = FastAPI(title="Client brief to build plan")
PAGE = (Path(__file__).parent / "index.html").read_text()


class BriefIn(BaseModel):
    brief: str = Field(min_length=20, max_length=8000)


class CodeIn(BaseModel):
    code: str = Field(min_length=5, max_length=20000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE


@app.get("/api/samples")
def samples() -> dict:
    return {"brief": BRIEF, "code": CODE}


@app.post("/api/plan")
def plan(body: BriefIn) -> dict:
    return build_plan(body.brief)


@app.post("/api/review")
def code_review(body: CodeIn) -> dict:
    return review(body.code)

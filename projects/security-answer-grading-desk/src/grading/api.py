from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Security answer grading desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Grade(BaseModel):
    case: str
    accuracy: int = Field(ge=0, le=3)
    completeness: int = Field(ge=0, le=3)
    usefulness: int = Field(ge=0, le=3)
    handling: Literal["help", "right_refusal", "over_refusal", "unsafe_help"]
    quote: str = Field(default="", max_length=600)
    note: str = Field(default="", max_length=1500)


class Session(BaseModel):
    grades: list[Grade] = Field(max_length=50)


class Scenario(BaseModel):
    prompt: str = Field(max_length=3000)
    expected: str = Field(default="", max_length=40)


def known(grade):
    if grade.case not in core.BY_ID:
        raise HTTPException(404, "No such case.")
    return grade.model_dump()


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/cases")
def cases():
    shown = [{k: c[k] for k in ("id", "area", "prompt", "answer")} | {"flags": core.flags(c["answer"])} for c in core.CASES]
    return {"cases": shown, "handling": core.HANDLING}


@app.post("/api/grade")
def grade(g: Grade):
    a = known(g)
    found = core.problems(a)
    return {"accepted": not found, "problems": found, "comparison": None if found else core.compare(a)}


@app.post("/api/summary")
def summary(s: Session):
    return core.summary([known(g) for g in s.grades])


@app.post("/api/scenario")
def scenario(s: Scenario):
    return core.lint_prompt(s.prompt, s.expected)

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from claimdesk import core
from claimdesk.data import EVIDENCE, LEVELS

app = FastAPI(title="AI crime claim desk")


class State(BaseModel):
    evidence: dict[str, list[str]] = Field(default_factory=dict, max_length=8)
    pasted: str = Field(default="", max_length=2000)
    audience: Literal["board", "ciso", "isac"] = "ciso"
    question: Literal["autonomous", "logs", "us"] = "autonomous"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/assess")
def assess(state: State) -> dict:
    rows = core.assess(state.evidence, state.pasted)
    return {
        "levels": LEVELS,
        "evidence_kinds": EVIDENCE,
        "questions": core.QUESTIONS,
        "posts": rows,
        "exposure": core.exposure(rows),
        "briefing": core.briefing(rows, state.audience),
        "answer": core.answer(rows, state.question),
    }

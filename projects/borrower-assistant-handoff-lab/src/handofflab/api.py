from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, evals, llm

app = FastAPI(title="Borrower assistant handoff lab")
INDEX = Path(__file__).parent / "static" / "index.html"


class Step(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    amount_due: str | None = Field(default=None, pattern=r"^\$\d{1,6}\.\d{2}$")
    servicing_up: bool = True


class Conversation(BaseModel):
    design: str = "contract"
    steps: list[Step] = Field(min_length=1, max_length=20)
    use_model: bool = False


def check_design(design: str) -> str:
    if design not in core.DESIGNS:
        raise HTTPException(404, "unknown design")
    return design


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok", "golden_cases": len(evals.GOLDEN), "model_configured": llm.enabled()}


@app.get("/api/designs")
def designs():
    return {"designs": core.DESIGNS, "reads": core.READS}


@app.post("/api/converse")
def converse(c: Conversation, request: Request):
    """Stateless: the page sends the whole conversation and it is replayed. The model, if asked, routes only the last turn."""
    s = core.Session(design=check_design(c.design))
    visitor = request.headers.get("x-forwarded-for", "")[:64]
    turns = []
    for i, step in enumerate(c.steps):
        if step.amount_due:
            s.amount_due = step.amount_due
        s.servicing_up = step.servicing_up
        router = (lambda t: llm.route_with_model(t, visitor)) if c.use_model and i == len(c.steps) - 1 else None
        turns.append({"text": step.text, **core.turn(s, step.text, router)})
    return {"turns": turns}


@app.get("/api/evaluate/{design}")
def run_eval(design: str):
    return evals.evaluate(check_design(design))


@app.get("/api/contract")
def contract():
    return evals.contract_document()

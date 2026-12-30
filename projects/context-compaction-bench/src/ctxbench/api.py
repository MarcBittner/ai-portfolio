from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import core, data

app = FastAPI(title="Context compaction bench", docs_url=None, redoc_url=None)
PAGE = Path(__file__).with_name("page.html")
Budget = Field(1200, ge=100, le=20000)
Price = Field(3.0, ge=0, le=1000)


class Run(BaseModel):
    session: str = Field(max_length=60000)
    facts: list[str] = Field(min_length=1, max_length=30)
    budget: int = Budget
    price: float = Price


class Suite(BaseModel):
    budget: int = Budget
    price: float = Price


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/cases")
def cases():
    return [
        {"id": c["id"], "title": c["title"], "next": c["next"], "facts": c["facts"], "session": "\n".join(core.line(t) for t in c["turns"])}
        for c in data.CASES
    ]


@app.post("/api/run")
def run(body: Run):
    facts = [f.strip() for f in body.facts if f.strip()]
    if not facts:
        raise HTTPException(422, "facts: write at least one fact the next step needs")
    try:
        turns = core.parse(body.session)
    except ValueError as e:
        raise HTTPException(422, f"session: {e}") from None
    if len(turns) > 400:
        raise HTTPException(422, "session: at most 400 turns")
    full = [core.line(t) for t in turns]
    absent = [f for f in facts if core.norm(f) not in core.norm("\n".join(full))]
    if absent:
        raise HTTPException(422, f"facts: not found in the session: {'; '.join(absent)}")
    return {"full_tokens": core.size(full), "turns": len(turns), "results": core.score(turns, facts, body.budget, body.price)}


@app.post("/api/suite")
def suite(body: Suite):
    return core.evaluate(data.CASES, body.budget, body.price)

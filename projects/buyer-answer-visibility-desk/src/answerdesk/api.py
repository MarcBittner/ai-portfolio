from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, data, page

app = FastAPI(title="Buyer answer visibility desk")
STATIC = Path(__file__).parent / "static"


class Edit(BaseModel):
    q: str = Field(max_length=40)
    engine: str = Field(max_length=40)
    text: str = Field(min_length=1, max_length=4000)
    sources: list[str] = Field(default_factory=list, max_length=12)


class State(BaseModel):
    edits: list[Edit] = Field(default_factory=list, max_length=24)


class Html(BaseModel):
    html: str = Field(min_length=1, max_length=60000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {"brand": data.BRAND, "rivals": data.RIVALS, "engines": data.ENGINES, "questions": data.QUESTIONS,
            "facts": list(data.FACTS.values()), "pages": {"weak": data.WEAK_PAGE, "fixed": data.FIXED_PAGE}}


@app.post("/api/audit")
def audit(state: State):
    edits = {}
    for e in state.edits:
        if e.q not in data.QUESTIONS or e.engine not in data.ENGINES:
            raise HTTPException(422, "edits: unknown question or assistant")
        edits[(e.q, e.engine)] = {"text": e.text, "sources": [s[:300] for s in e.sources]}
    return core.audit(edits)


@app.post("/api/page")
def check_page(body: Html):
    return {"checks": page.check(body.html)}

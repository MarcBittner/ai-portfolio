import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, check, data, evals

app = FastAPI(title="Lease and permit finding check")
STATIC = Path(__file__).parent / "static"


class Edits(BaseModel):
    """Changed document text by document: one string per line, in order."""
    edits: dict[str, list[str]] = Field(default_factory=dict)


class Own(Edits):
    doc: str
    quote: str = Field(max_length=300)
    value: str = Field(max_length=60)


class Ask(Edits):
    question: str = Field(min_length=5, max_length=200)


def docs_with(edits: dict[str, list[str]]) -> dict:
    docs = copy.deepcopy(data.DOCS)
    for key, lines in edits.items():
        if key not in docs or len(lines) != len(docs[key]["lines"]) or any(len(t) > 300 for t in lines):
            raise HTTPException(422, f"edits.{key}: unknown document, wrong line count or a line over 300 characters")
        docs[key]["lines"] = [(p, t, c) for (p, _, c), t in zip(docs[key]["lines"], lines, strict=True)]
    return docs


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/docs")
def docs():
    return data.DOCS


@app.post("/api/review")
def review(e: Edits):
    return agent.review(docs_with(e.edits))


@app.post("/api/check")
def own(o: Own):
    f = {"claim": "", "value": o.value, "rule": "quoted", "cites": [{"doc": o.doc, "quote": o.quote}]}
    return check.verify(f, docs_with(o.edits))


@app.post("/api/ask")
def ask(a: Ask, request: Request):
    who = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    try:
        return agent.ask_model(a.question, docs_with(a.edits), who)
    except RuntimeError as e:
        raise HTTPException(503, f"No live answer: {e}. The review above needs no model.") from e


@app.get("/api/evals")
def run_evals():
    return evals.report()

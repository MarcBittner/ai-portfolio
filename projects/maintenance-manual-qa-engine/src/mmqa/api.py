from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evals, llm
from .golden import SAMPLES
from .manuals import DOCS, SECTIONS

app = FastAPI(title="maintenance-manual-qa-engine")
STATIC = Path(__file__).parent / "static"
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    chunker: str = "layout"
    strategy: str = "hybrid_rerank"
    use_model: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/info")
def info():
    return {"samples": SAMPLES, "gateway": bool(llm.gateway_url()), "docs": DOCS,
            "chunks": {m: len(agent.index_for(m).chunks) for m in ("layout", "naive")}}


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    if body.chunker not in ("layout", "naive") or body.strategy not in ("bm25", "hybrid", "hybrid_rerank"):
        raise HTTPException(422, "unknown chunker or strategy")
    return agent.ask(body.question, body.chunker, body.strategy, body.use_model, _visitor(request))


@app.get("/api/chunks")
def chunks(chunker: str = "layout"):
    if chunker not in ("layout", "naive"):
        raise HTTPException(422, "unknown chunker")
    return [{"id": c.id, "cite": c.cite, "kind": c.kind, "text": c.text} for c in agent.index_for(chunker).chunks]


@app.get("/api/pages")
def pages():
    return [{"doc": DOCS[s["doc"]], "page": s["page"], "sec": s["sec"], "title": s["title"], "kind": s["kind"]} for s in SECTIONS]


@app.get("/api/eval")
def run_eval():
    if "r" not in _eval_cache:
        _eval_cache["r"] = evals.run_all()
    return _eval_cache["r"]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

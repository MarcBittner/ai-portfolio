from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, budget, evals, llm
from .corpus import DOCS, SECTIONS
from .golden import GOLDEN, SAMPLES

app = FastAPI(title="flight-deck-document-assistant")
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
    refuse = sum(1 for g in GOLDEN if g.get("refuse"))
    return {"samples": SAMPLES, "gateway": bool(llm.gateway_url()), "docs": DOCS, "golden": {"answerable": len(GOLDEN) - refuse, "unanswerable": refuse},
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


class ReplayIn(BaseModel):
    questions: int = Field(default=5, ge=1, le=40)


@app.get("/api/budget")
def budget_state():
    return budget.BUDGET.state()


@app.post("/api/budget/replay")
def budget_replay(body: ReplayIn):
    """Charge simulated crew questions to the meter, without calling a model, so the alarm can be seen."""
    answerable = [g["q"] for g in GOLDEN if not g.get("refuse")]
    for i in range(body.questions):
        tokens_in = budget.estimate(agent.SYSTEM + answerable[i % len(answerable)]) + 420
        if budget.BUDGET.reserve(tokens_in, agent.MAX_OUT):
            budget.BUDGET.settle(agent.MAX_OUT, 90)
    return budget.BUDGET.state()


@app.post("/api/budget/reset")
def budget_reset():
    budget.BUDGET.reset()
    return budget.BUDGET.state()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

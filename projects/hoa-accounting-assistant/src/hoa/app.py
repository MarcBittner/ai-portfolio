from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, data
from .search import evaluate

app = FastAPI(title="HOA accounting assistant")
store = agent.Store()


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = True
    hybrid: bool = True
    actions: bool = True


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    visitor = request.client.host if request.client else ""
    return agent.ask(store, body.question, use_model=body.use_model, hybrid=body.hybrid,
                     actions=body.actions, visitor=visitor)


@app.get("/api/drafts")
def drafts():
    return {"drafts": store.drafts, "audit": store.audit}


@app.post("/api/drafts/{draft_id}")
def decide(draft_id: str, body: Decision):
    try:
        return agent.decide(store, draft_id, body.approve)
    except KeyError:
        raise HTTPException(404, "no such draft") from None


@app.get("/api/data")
def pipeline():
    lat = sorted(store.metrics["latency_ms"])
    return {"bronze": len(data.BRONZE), "silver": len(store.clean), "rejected": store.rejected,
            "gold": list(store.accounts().values()), "freshness": data.freshness(),
            "metrics": {**{k: v for k, v in store.metrics.items() if k != "latency_ms"},
                        "median_ms": lat[len(lat) // 2] if lat else None}}


@app.get("/api/eval")
def eval_():
    return evaluate(store.index)


@app.post("/api/reset")
def reset():
    store.reset()
    return {"status": "reset"}


WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import analytics, assistant, data, embed, evaluate, rules
from .gate import Gate
from .graph import ExportError, Graph, parse

STATIC = Path(__file__).parent / "static"
MAX_BODY = 120_000

app = FastAPI(title="it-investment-assistant", docs_url=None, redoc_url=None)
gate = Gate()


class Exports(BaseModel):
    inventory_csv: str
    settings: str
    state_json: str = ""


class Base(BaseModel):
    exports: Exports | None = None


class AskIn(Base):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = True


class AdviseIn(Base):
    budget: int = Field(default=250_000, ge=0, le=10**9)


class ProposeIn(Base):
    asset: str
    action: str = Field(pattern="^(replace|invest|consolidate|retire)$")


class DecideIn(BaseModel):
    approve: bool


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@lru_cache(maxsize=1)
def _sample() -> Graph:
    return parse(**data.exports())


def _graph(body: Base) -> Graph:
    if body.exports is None:
        return _sample()
    try:
        return parse(**body.exports.model_dump())
    except ExportError as exc:
        raise HTTPException(422, str(exc)) from exc


def _view(g: Graph) -> dict:
    return {"assets": [{"id": a.id, "name": a.name, "kind": a.kind, "annual_cost": a.annual_cost} for a in g.assets.values()],
            "edges": [{"from": a, "to": b, "evidence": e} for (a, b), e in g.edges.items()], "unresolved": g.unresolved}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample():
    return data.exports()


@app.post("/api/ingest")
def ingest(body: Base):
    return {**_view(_graph(body)), "backend": embed.backend()}


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return assistant.ask(_graph(body), body.question, body.use_model, fwd.split(",")[0].strip())


@app.post("/api/advise")
def advise(body: AdviseIn):
    recs = rules.recommend(_graph(body))
    return {"recommendations": recs, "funding": rules.fund(recs, body.budget), "analytics": analytics.run(recs)}


@app.post("/api/propose")
def propose(body: ProposeIn):
    g = _graph(body)
    if body.asset not in g.assets:
        raise HTTPException(404, "unknown asset")
    return gate.propose(g, body.asset, body.action)


@app.post("/api/decide/{pid}")
def decide(pid: int, body: DecideIn):
    try:
        return gate.decide(pid, body.approve)
    except KeyError as exc:
        raise HTTPException(404, "unknown proposal") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/eval")
def run_eval():
    return evaluate.run()

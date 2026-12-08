"""FastAPI service: analyze a prospect, benchmark index designs, recommend and validate."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from vsbench import __version__, agent, corpus, evaluate, llm
from vsbench.bench import PRICE

STATIC = Path(__file__).parent / "static"


def _warm() -> None:
    for pid in corpus.sample_ids():
        agent.recommend(corpus.sample(pid))
    evaluate.run()


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(title="vector-search-poc-benchmarker", version=__version__, lifespan=lifespan)


class Req(BaseModel):
    prospect: str
    use_model: bool = False
    code: str | None = None


def _get(pid: str):
    if pid not in corpus.SPECS:
        raise HTTPException(404, f"unknown prospect {pid}")
    return corpus.sample(pid)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.enabled()}


@app.get("/prospects")
def prospects() -> dict:
    out = []
    for pid in corpus.sample_ids():
        p = corpus.sample(pid)
        out.append({"id": pid, "title": p.title, "summary": p.summary, "notes": p.notes,
                    "docs": len(p.docs), "queries": len(p.queries),
                    "sample_documents": [{"id": d.id, p.filter_field: d.meta, "text": d.text[:220]}
                                         for d in p.docs[:2]],
                    "sample_queries": [q.text for q in p.queries[:3]]})
    return {"prospects": out, "price_card": {**PRICE, "note": "illustrative, not a vendor price list"},
            "gateway": llm.enabled()}


@app.post("/analyze")
def analyze(req: Req, request: Request) -> dict:
    return agent.analyze(_get(req.prospect), req.use_model, _visitor(request))


@app.post("/recommend")
def recommend(req: Req, request: Request) -> dict:
    return agent.recommend(_get(req.prospect), req.use_model, _visitor(request))


@app.post("/fix")
def fix(req: Req, request: Request) -> dict:
    if not req.code:
        raise HTTPException(422, "code is required")
    return agent.fix_and_rerun(_get(req.prospect), req.code, req.use_model, _visitor(request))


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

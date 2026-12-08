"""FastAPI service for the retrieval-quality bench."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from ragbench import __version__, llm
from ragbench.bench import (
    DEFAULT_GRID,
    MAX_SWEEP,
    expand_grid,
    get_index,
    leaderboard,
    run_config,
    search,
)
from ragbench.chunking import CHUNKERS
from ragbench.corpus import docs, queries
from ragbench.embed import EMBEDDERS
from ragbench.models import QueryRequest, RunRequest, SweepRequest
from ragbench.rerank import RERANKERS
from ragbench.retrieval import RETRIEVALS

HERE = Path(__file__).parent
STATIC_DIR = HERE / "static"
FINDINGS = HERE / "data" / "findings.json"

app = FastAPI(title="rag-lab", version=__version__,
              description="Measure RAG retrieval quality instead of asserting it.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "docs": len(docs()),
            "queries": len(queries()), "ollama": llm.reachable()}


@app.get("/providers")
def providers() -> dict:
    out = llm.providers_status()
    out["axes"] = {"chunkers": CHUNKERS, "embedders": EMBEDDERS,
                   "retrievals": RETRIEVALS, "rerankers": RERANKERS}
    out["max_sweep"] = MAX_SWEEP
    return out


@app.get("/corpus")
def corpus() -> dict:
    return {
        "docs": [{"id": d.id, "title": d.title, "words": len(d.text.split())}
                 for d in docs()],
        "queries": [{"id": q.id, "query": q.text, "gold": list(q.gold)}
                    for q in queries()],
    }


@app.get("/findings")
def findings() -> dict:
    return json.loads(FINDINGS.read_text(encoding="utf-8"))


@app.get("/default-grid")
def default_grid() -> dict:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in DEFAULT_GRID.items()}


@app.post("/run")
def run(req: RunRequest) -> dict:
    return run_config(req.config.to_config(), req.seed, req.use_llm, req.provider,
                      req.detail)


@app.post("/sweep")
def run_sweep(req: SweepRequest) -> dict:
    cfgs = expand_grid(req.chunkers, req.sizes, req.overlaps, req.embedders,
                       req.retrievals, req.rerankers, req.k)
    if not cfgs:
        raise HTTPException(status_code=422, detail="grid is empty (overlap >= size?)")
    if len(cfgs) > MAX_SWEEP:
        raise HTTPException(
            status_code=422,
            detail=f"grid has {len(cfgs)} configs; the cap is {MAX_SWEEP}")
    results = [run_config(c, req.seed, req.use_llm, req.provider) for c in cfgs]
    board = leaderboard(results, req.sort_by)
    return {"n_configs": len(board), "seed": req.seed, "sort_by": req.sort_by,
            "leaderboard": board}


@app.post("/query")
def query(req: QueryRequest) -> dict:
    cfg = req.config.to_config()
    idx = get_index(cfg, req.seed)
    hits, used = search(idx, cfg, req.query)
    gold: set[str] = set()
    for q in queries():
        if q.text == req.query:
            gold = set(q.gold)
    return {
        "query": req.query, "config": req.config.model_dump(), "reranker_used": used,
        "embedder_used": idx.embedder_used,
        "results": [
            {"rank": r, "chunk_id": idx.chunks[i].id, "doc_id": idx.chunks[i].doc_id,
             "score": round(s, 5), "text": idx.chunks[i].text,
             "is_gold": idx.chunks[i].doc_id in gold}
            for r, (i, s) in enumerate(hits[:req.top], 1)
        ],
    }


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

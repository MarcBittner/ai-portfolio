from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import evaluate as ev
from .data import DOMAINS
from .experiment import MAX_N, MIN_N, TEST, run_llm, run_offline

STATIC = Path(__file__).parent / "static"
LLM_RUNS_PER_VISITOR = 6

app = FastAPI(title="prototype-ab-significance-lab", docs_url=None, redoc_url=None)
_llm_runs: Counter[str] = Counter()
_eval_cache: dict = {}


def _domain(name: str) -> str:
    if name not in DOMAINS:
        raise HTTPException(404, "unknown idea")
    return name


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/ideas")
def ideas():
    return {"ideas": [{"id": k, "title": v["title"], "idea": v["idea"]} for k, v in DOMAINS.items()],
            "default_n": TEST, "min_n": MIN_N, "max_n": MAX_N}


@app.get("/api/experiment")
def experiment(idea: str, seed: int = 1, n: int = TEST):
    if not MIN_N <= n <= MAX_N:
        raise HTTPException(422, f"n must be between {MIN_N} and {MAX_N}")
    return run_offline(_domain(idea), seed % 10_000, 2000, n)


@app.post("/api/llm")
def llm_variant(idea: str, request: Request, seed: int = 1):
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    visitor = visitor.split(",")[0].strip()
    if _llm_runs[visitor] >= LLM_RUNS_PER_VISITOR:
        raise HTTPException(429, "model-run limit reached for this visitor")
    _llm_runs[visitor] += 1
    return run_llm(_domain(idea), seed % 10_000, visitor)


@app.get("/api/eval")
def run_eval():
    if not _eval_cache:
        _eval_cache.update(ev.run())
    return _eval_cache

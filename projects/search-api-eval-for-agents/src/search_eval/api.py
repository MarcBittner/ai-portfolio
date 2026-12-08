from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import llm
from .agent import ask, case
from .data import AS_OF, BACKENDS, PROSPECTS
from .diagnose import diagnose
from .evaluate import run as run_eval
from .metrics import benchmark
from .poc import generate

app = FastAPI(title="search-api-eval-for-agents", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _prospect(pid: str) -> dict[str, Any]:
    if pid not in PROSPECTS:
        raise HTTPException(404, f"unknown prospect {pid}")
    return PROSPECTS[pid]


class ProspectReq(BaseModel):
    prospect: str
    use_llm: bool = False


class DiagnoseReq(BaseModel):
    prospect: str
    config: dict[str, Any]


class AskReq(BaseModel):
    prospect: str
    question: str
    backend: str | None = None
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/prospects")
def prospects() -> list[dict[str, Any]]:
    return [{"id": p["id"], "name": p["name"], "tagline": p["tagline"]} for p in PROSPECTS.values()]


@app.get("/api/prospects/{pid}")
def prospect(pid: str) -> dict[str, Any]:
    p = _prospect(pid)
    return {"id": p["id"], "name": p["name"], "tagline": p["tagline"], "notes": p["notes"], "as_of": AS_OF,
            "weights": p["weights"],
            "questions": [{"id": q["id"], "text": q["text"], "fresh_days": q["fresh_days"]} for q in p["questions"]],
            "backends": {k: {"label": v["label"], "about": v["about"]} for k, v in BACKENDS.items()}}


@app.post("/api/benchmark")
def bench(req: ProspectReq) -> dict[str, Any]:
    _prospect(req.prospect)
    b = benchmark(req.prospect)
    for r in b["rows"]:
        r.pop("queries")
    return b


@app.post("/api/generate")
def gen(req: ProspectReq) -> dict[str, Any]:
    _prospect(req.prospect)
    return generate(req.prospect)


@app.post("/api/diagnose")
def diag(req: DiagnoseReq) -> dict[str, Any]:
    p = _prospect(req.prospect)
    if req.config.get("backend") not in BACKENDS:
        raise HTTPException(422, "config.backend must be one of " + ", ".join(BACKENDS))
    d = diagnose(p, req.config)
    d["validation"].pop("per_query", None)
    return d


@app.post("/api/case")
def case_ep(req: ProspectReq, request: Request) -> dict[str, Any]:
    _prospect(req.prospect)
    return case(benchmark(req.prospect), _visitor(request), req.use_llm)


@app.post("/api/ask")
def ask_ep(req: AskReq, request: Request) -> dict[str, Any]:
    p = _prospect(req.prospect)
    if req.question not in {q["id"] for q in p["questions"]}:
        raise HTTPException(404, f"unknown question {req.question}")
    if req.backend and req.backend not in BACKENDS:
        raise HTTPException(422, "unknown backend")
    return ask(req.prospect, req.question, req.backend, _visitor(request), req.use_llm)


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

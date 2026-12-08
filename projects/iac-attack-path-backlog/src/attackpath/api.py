"""HTTP API. Stateless: the client sends the sample or files plus the fixes approved so far."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import ai, evaluate
from .backlog import analyze, fixed_copy
from .hcl import HclError
from .repo import load_sample
from .reports import REPORTS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000
MAX_RESOURCES = 80
SAMPLE_NAMES = ("exposed", "hardened")

app = FastAPI(title="iac-attack-path-backlog", docs_url=None, redoc_url=None)


class RepoIn(BaseModel):
    sample: str = "exposed"
    terraform: str | None = Field(default=None, max_length=40_000)
    approved: list[str] = Field(default_factory=list, max_length=40)


class NarrateIn(RepoIn):
    path: str


class TriageIn(RepoIn):
    report: str = Field(min_length=10, max_length=2_000)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.exception_handler(HclError)
async def _hcl_error(_: Request, exc: HclError):
    return JSONResponse({"error": f"Could not read the Terraform: {exc}"}, status_code=422)


def _files(body: RepoIn) -> dict[str, str]:
    if body.terraform is not None:
        return {"pasted.tf": body.terraform}
    if body.sample not in SAMPLE_NAMES:
        raise HTTPException(404, "unknown sample")
    return load_sample(body.sample)


def _report(body: RepoIn) -> dict:
    files = _files(body)
    repo, _ = fixed_copy(files, [])
    if len(repo.resources) > MAX_RESOURCES:
        raise HTTPException(413, f"more than {MAX_RESOURCES} resources")
    known = {i["key"] for i in analyze(files)["backlog"]}
    if not set(body.approved) <= known:
        raise HTTPException(422, "unknown fix")
    return analyze(files, body.approved)


def _visitor(request: Request) -> str:
    return re.sub(r"[^\w\-]", "", request.headers.get("x-visitor-id", ""))[:64]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {
        "repos": {name: load_sample(name) for name in SAMPLE_NAMES},
        "reports": [{"id": k, "title": t, "text": x} for k, (t, _, x) in REPORTS.items()],
    }


@app.post("/api/analyze")
def run(body: RepoIn):
    out = _report(body)
    _, diffs = fixed_copy(_files(body), body.approved)
    out["applied"] = [{"key": k, "diff": d} for k, d in diffs.items()]
    return out


@app.post("/api/preview")
def preview(body: RepoIn, key: str):
    if key not in {i["key"] for i in _report(body)["backlog"]}:
        raise HTTPException(404, "not in the backlog")
    _, diffs = fixed_copy(_files(body), [*body.approved, key])
    before = len(_report(body)["paths"])
    after = len(analyze(_files(body), [*body.approved, key])["paths"])
    return {"key": key, "diff": diffs[key], "paths_before": before, "paths_after": after}


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    path = next((p for p in _report(body)["paths"] if p["id"] == body.path), None)
    if not path:
        raise HTTPException(404, "unknown path")
    return ai.narrate(path, _visitor(request))


@app.post("/api/brief")
def brief(body: RepoIn, request: Request):
    return ai.brief(_report(body), _visitor(request))


@app.post("/api/triage")
def triage(body: TriageIn, request: Request):
    return ai.triage(body.report, _report(body), _visitor(request))


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()

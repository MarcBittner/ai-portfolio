from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import evaluate, gate, llm, rules
from .samples import SAMPLES

app = FastAPI(title="ai-code-review-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class PasteReq(BaseModel):
    diff: str = Field(max_length=60000)
    title: str = Field(default="pasted change", max_length=120)
    claims: list[str] = []
    use_llm: bool = False


class RunReq(BaseModel):
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/queue")
def queue() -> dict[str, Any]:
    return {"changes": [{"id": c["id"], "title": c["title"], "claims": c["claims"]} for c in SAMPLES]}


@app.get("/api/conventions")
def conventions() -> list[dict[str, str]]:
    return [{"id": r.id, "sev": r.sev, "kind": r.kind, "title": r.title, "why": r.why, "fix": r.fix} for r in rules.RULES]


@app.post("/api/changes/{cid}/review")
def review_sample(cid: str, req: RunReq, request: Request) -> dict[str, Any]:
    c = next((s for s in SAMPLES if s["id"] == cid), None)
    if not c:
        raise HTTPException(404, f"unknown change {cid}")
    return gate.review(c["diff"], c["title"], c["claims"], _visitor(request), req.use_llm)


@app.post("/api/review")
def review_paste(req: PasteReq, request: Request) -> dict[str, Any]:
    if "+++ " not in req.diff:
        raise HTTPException(422, "paste a unified diff (lines starting with --- / +++ / @@)")
    return gate.review(req.diff, req.title, req.claims, _visitor(request), req.use_llm)


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return evaluate.run()


@app.get("/")
def index() -> HTMLResponse:
    return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))

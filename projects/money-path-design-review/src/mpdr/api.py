from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, llm

STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000
MAX_OPTIONS = 12

app = FastAPI(title="money-path-design-review", docs_url=None, redoc_url=None)


class ReviewIn(BaseModel):
    design: str = "premium-ledger"
    chosen: str | None = None
    weights: dict[str, float] = Field(default_factory=dict)
    custom: dict | None = None


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {
        "axes": list(engine.AXES),
        "weights": engine.DEFAULT_WEIGHTS,
        "designs": {
            k: {"label": v["label"], "problem": v["problem"], "chosen": v["chosen"], "target_tps": v["target_tps"],
                "budget": v["budget"], "deadline_weeks": v["deadline_weeks"], "options": {n: o["label"] for n, o in v["options"].items()}}
            for k, v in engine.DESIGNS.items()
        },
        "rules": {k: {"title": v[0], "severity": v[1]} for k, v in engine.RULES.items()},
    }


def _run(body: ReviewIn) -> tuple[dict, dict]:
    if body.custom is not None:
        design = body.custom
        if not isinstance(design.get("options"), dict) or len(design["options"]) > MAX_OPTIONS:
            raise HTTPException(422, "custom design needs an options object with at most 12 options")
    elif body.design in engine.DESIGNS:
        design = {**engine.DESIGNS[body.design]}
    else:
        raise HTTPException(404, "unknown design")
    if body.chosen:
        design = {**design, "chosen": body.chosen}
    if any(w < 0 for w in body.weights.values()) or set(body.weights) - set(engine.AXES):
        raise HTTPException(422, "weights must be non-negative and name one of the five axes")
    try:
        return design, engine.review(design, body.weights)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, f"input does not match the expected shape: {exc}") from exc


@app.post("/api/review")
def review(body: ReviewIn):
    design, result = _run(body)
    return {**result, "adr": engine.adr(design, result)}


@app.post("/api/rationale")
def rationale(body: ReviewIn, request: Request):
    _, result = _run(body)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(result, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}

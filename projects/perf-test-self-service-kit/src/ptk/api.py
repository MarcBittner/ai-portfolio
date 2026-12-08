from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import guidance, llm, scriptgen
from .analyze import analyze, facts_line, note, numbers, spark
from .data import SCENARIOS, build, catalog
from .evaluate import run as run_eval

app = FastAPI(title="perf-test-self-service-kit", version="0.1.0")
STATIC = Path(__file__).parent / "static"
LIMIT_LABEL = "offline rules (the free model's visitor limit is reached; try again later)"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class RunReq(BaseModel):
    scenario: str
    seed: int = Field(0, ge=0, lt=100)
    use_llm: bool = False


class DescribeReq(BaseModel):
    text: str = Field(min_length=10, max_length=600)
    use_llm: bool = False


class AskReq(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/scenarios")
def scenarios() -> list[dict[str, str]]:
    return catalog()


@app.get("/api/sample")
def sample() -> dict[str, str]:
    return {"text": scriptgen.SAMPLE}


@app.post("/api/analyze")
def analyze_run(req: RunReq, request: Request) -> dict[str, Any]:
    if req.scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {req.scenario}")
    run = build(req.scenario, req.seed)
    res = analyze(run)
    facts = facts_line(run, res)
    text, source = note(run, res), llm.source_label(None)
    if req.use_llm and llm.enabled():
        try:
            reply = llm.chat("You write a two-sentence performance finding for a merge request. Use only the facts given and name the service.",
                             facts, _visitor(request), 80)
        except llm.LimitReached:
            reply, source = None, LIMIT_LABEL
        if reply:
            if run["service"] in reply.text and numbers(reply.text) <= numbers(facts):
                text, source = text + "\n\n" + reply.text, llm.source_label(reply)
            else:
                source = llm.source_label(reply, rejected=True)
    return {"run": run, "analysis": res, "baseline_spark": spark([b["p95_ms"] for b in run["baseline"]] + [run["candidate"]["p95_ms"]]),
            "note": text, "source": source}


@app.post("/api/generate")
def generate(req: DescribeReq, request: Request) -> dict[str, Any]:
    profile, source = scriptgen.parse(req.text), llm.source_label(None)
    if req.use_llm and llm.enabled():
        try:
            reply = llm.chat('Extract a load-test profile as JSON only: {"service":str,"endpoints":[{"method":str,"path":str,"weight":int}],'
                             '"rps":number,"duration_min":int,"p95_ms":number,"err_pct":number}. Weights add up to 100.',
                             req.text, _visitor(request), 200)
        except llm.LimitReached:
            reply, source = None, LIMIT_LABEL
        if reply:
            model_profile = scriptgen.from_model_json(reply.text, req.text)
            if model_profile:
                profile, source = model_profile, llm.source_label(reply) + " (profile accepted: it passed the same validator)"
            else:
                source = llm.source_label(reply, rejected=True)
    errs = scriptgen.validate(profile, req.text)
    if errs:
        return {"profile": profile, "errors": errs, "source": source}
    return {**scriptgen.render(profile), "errors": [], "source": source}


@app.post("/api/ask")
def ask(req: AskReq, request: Request) -> dict[str, Any]:
    hits = guidance.search(req.question, 3)
    out: dict[str, Any] = {"sections": hits}
    if not hits:
        return {**out, "answer": "No guidance section matches.", "source": llm.source_label(None)}
    offline = f"{hits[0]['id']} {hits[0]['title']}: {hits[0]['text']}"
    if not (req.use_llm and llm.enabled()):
        return {**out, "answer": offline, "source": llm.source_label(None)}
    ctx = "\n".join(f"[{h['id']}] {h['text'][:260]}" for h in hits[:2])
    try:
        reply = llm.chat("Answer in two sentences from the guidance sections only and cite section ids in square brackets.",
                         f"Question: {req.question}\n{ctx}", _visitor(request), 90)
    except llm.LimitReached:
        return {**out, "answer": offline, "source": LIMIT_LABEL}
    if reply:
        cited = set(re.findall(r"\[(PR-\d+)\]", reply.text))
        if cited and cited <= {h["id"] for h in hits[:2]} and numbers(reply.text) <= numbers(ctx):
            return {**out, "answer": reply.text, "source": llm.source_label(reply)}
    return {**out, "answer": offline, "source": llm.source_label(reply, rejected=reply is not None)}


@lru_cache(maxsize=1)
def _eval() -> dict[str, Any]:
    return run_eval()


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return _eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

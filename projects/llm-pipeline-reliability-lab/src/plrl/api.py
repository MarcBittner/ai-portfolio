from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evals, live
from . import pipeline as P
from .data import CASES, PROMPTS, SAMPLES

app = FastAPI(title="LLM pipeline reliability lab")
STATIC = Path(__file__).parent / "static"


class Setup(BaseModel):
    prompt_version: str | None = None
    prompt_text: str | None = Field(default=None, max_length=3000)
    preset: str = "resilient"
    config: dict | None = None
    outage: bool = False


class RunReq(Setup):
    text: str = Field(min_length=1, max_length=600)


class GateReq(BaseModel):
    baseline: Setup
    candidate: Setup


class LiveReq(BaseModel):
    prompt_version: str = "v2"
    text: str = Field(min_length=1, max_length=600)


def resolve(s: Setup) -> tuple[str, P.Config, str]:
    if s.prompt_text:
        prompt, label = s.prompt_text, "edited prompt"
    elif s.prompt_version in PROMPTS:
        prompt, label = PROMPTS[s.prompt_version]["text"], s.prompt_version
    else:
        raise HTTPException(422, "unknown prompt version")
    if s.config:
        allowed = {k: v for k, v in s.config.items() if k in P.Config.__dataclass_fields__ and k != "name"}
        cfg = P.Config(name="custom", **allowed)
    elif s.preset in P.PRESETS:
        cfg = P.PRESETS[s.preset]
    else:
        raise HTTPException(422, "unknown preset")
    cfg = P.Config(**{**cfg.to_dict(), "retries": max(0, min(3, int(cfg.retries)))})
    return prompt, cfg, label


def _summary(m: dict) -> dict:
    return {k: v for k, v in m.items() if k != "rows"} | {"failures": [r for r in m["rows"] if not (r["valid"] and r["cat_ok"] and r["pri_ok"] and r["email_ok"])]}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def state() -> dict:
    return {
        "prompts": PROMPTS, "presets": {k: v.to_dict() for k, v in P.PRESETS.items()}, "samples": SAMPLES, "cases": len(CASES),
        "thresholds": {"min_accuracy": evals.MIN_ACCURACY, "max_accuracy_drop": evals.MAX_ACCURACY_DROP, "max_class_drop": evals.MAX_CLASS_DROP,
                       "min_valid": evals.MIN_VALID, "max_p95_growth": evals.MAX_P95_GROWTH, "max_cost_growth": evals.MAX_COST_GROWTH},
    }


@app.post("/api/run")
def run(req: RunReq) -> dict:
    prompt, cfg, label = resolve(req)
    r = P.run(prompt, req.text, "adhoc:" + req.text, cfg, None, req.outage)
    return {"prompt": label, "config": cfg.to_dict(), "ok": r.ok, "ticket": r.ticket, "served_by": r.served_by, "attempts": r.attempts,
            "latency_ms": r.latency_ms, "cost": round(r.cost, 8), "error": r.error, "spans": r.spans}


@app.post("/api/eval")
def run_eval(req: Setup) -> dict:
    prompt, cfg, label = resolve(req)
    return {"prompt": label} | _summary(evals.run_eval(prompt, cfg, req.outage))


@app.post("/api/gate")
def run_gate(req: GateReq) -> dict:
    bp, bc, bl = resolve(req.baseline)
    cp, cc, cl = resolve(req.candidate)
    base, cand = evals.run_eval(bp, bc, req.baseline.outage), evals.run_eval(cp, cc, req.candidate.outage)
    return {"baseline": {"prompt": bl} | _summary(base), "candidate": {"prompt": cl} | _summary(cand), "gate": evals.gate(base, cand)}


@app.post("/api/live")
def run_live(req: LiveReq, request: Request) -> dict:
    if req.prompt_version not in PROMPTS:
        raise HTTPException(422, "unknown prompt version")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return live.spot_check(PROMPTS[req.prompt_version]["text"], req.text, visitor)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

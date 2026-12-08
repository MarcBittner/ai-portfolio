from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, lab, llm, postmortem, sim

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="chaos-experiment-postmortem-lab", docs_url=None, redoc_url=None)
GUIDED = ["pod_kill-session-cache", "partition-onprem-link", "az_loss-a"]


class NarrateIn(BaseModel):
    kind: str = Field(pattern="^(hypothesis|postmortem)$")
    id: str = Field(max_length=80)
    fixes: str = Field(default="", max_length=200)


def _fixes(raw: str) -> list[str]:
    try:
        return lab.parse_fixes(raw)
    except KeyError:
        raise HTTPException(404, "unknown fix") from None


def _run(fid: str, fixes: list[str], guard: bool = True) -> dict:
    try:
        return lab.run(fid, fixes, guard)
    except KeyError:
        raise HTTPException(404, "unknown experiment") from None


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/topology")
def topology():
    t = sim.topology()
    return {"entry": sim.ENTRY, "entry_rps": sim.ENTRY_RPS, "slo": {"target_pct": sim.SLO_TARGET * 100, "budget_minutes_per_month": round(sim.BUDGET_MIN, 1), "hypothesis_success_pct": sim.HYP_SUCCESS * 100, "hypothesis_p99_ms": sim.HYP_P99_MS, "page_burn_rate": sim.PAGE_BURN},
            "baseline": {k: sim.solve(t)[k] for k in ("error_pct", "p99_ms")},
            "services": [{"name": s.name, "replicas": s.azs, "onprem": s.onprem, "deps": [{"name": d.name, "retries": d.retries, "timeout_ms": d.timeout_ms, "breaker": d.breaker, "critical": d.critical} for d in s.deps]} for s in t.values()],
            "fixes": [{"id": k, "text": v} for k, v in sim.FIXES.items()]}


@app.get("/api/experiments")
def experiments(fixes: str = Query(default="", max_length=200)):
    return {"experiments": [{**r, "guided": r["id"] in GUIDED} for r in lab.ranked(_fixes(fixes))]}


@app.get("/api/run/{fid}")
def run(fid: str, fixes: str = Query(default="", max_length=200)):
    return {**_run(fid, _fixes(fixes)), "manifest": postmortem.manifest.render(lab.fault_by_id(fid))}


@app.get("/api/postmortem/{fid}")
def postmortem_draft(fid: str, fixes: str = Query(default="", max_length=200)):
    fx = _fixes(fixes)
    r = _run(fid, fx)
    return postmortem.draft(r, lab.topo_with(fx), [s["text"] for s in r["suggested_fixes"]])


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    fx = _fixes(body.fixes)
    r = _run(body.id, fx)
    if body.kind == "hypothesis":
        facts, template = llm.hypothesis_facts(r)
    else:
        facts, template = llm.postmortem_facts(postmortem.draft(r, lab.topo_with(fx), [s["text"] for s in r["suggested_fixes"]]))
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    note = llm.narrate(facts, template, visitor)
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}

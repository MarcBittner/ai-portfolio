"""FastAPI app: load-test a virtual-phone fleet plan, model the capacity, let a model propose a plan and write the memo."""
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from phonefleet import __version__, capacity, gateway, llm, sim

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="virtual-phone-fleet-capacity-lab", version=__version__)


class SimIn(BaseModel):
    scenario: str
    plan: dict | None = None


class ProposeIn(BaseModel):
    scenario: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class MemoIn(BaseModel):
    scenario: str
    growth: float = Field(default=25, ge=0, le=200)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _scenario(name: str) -> str:
    if name not in sim.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return name


@lru_cache(maxsize=256)
def _run(scenario: str, plan: sim.Plan) -> dict:
    return sim.run(scenario, plan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(sim.SCENARIOS), "pools": len(sim.POOLS)}


@app.get("/api/config")
def config() -> dict:
    return {"llm_gateway": gateway.configured(), "scenarios": {k: {"label": v["label"], "text": v["text"]} for k, v in sim.SCENARIOS.items()},
            "default_plan": asdict(sim.DEFAULT), "bounds": {k: list(v) for k, v in sim.BOUNDS.items()},
            "slo": {"p95_wait_s": sim.SLO_P95_WAIT_S, "failed_pct": sim.SLO_REJECT_PCT, "max_wait_s": sim.MAX_WAIT_S, "horizon_min": sim.HORIZON_MIN},
            "pools": {k: {kk: v[kk] for kk in ("label", "spp", "boot_s", "recycle_s", "mean_min", "host_cost_h", "lead_weeks")} for k, v in sim.POOLS.items()}}


@app.post("/api/simulate")
def simulate(body: SimIn) -> dict:
    sc = _scenario(body.scenario)
    plan = sim.DEFAULT
    if body.plan is not None:
        plan, errs = sim.validate(body.plan)
        if errs:
            raise HTTPException(422, "; ".join(errs))
    return _run(sc, plan)


@app.get("/api/capacity")
def capacity_model(growth: float = 25) -> dict:
    if not 0 <= growth <= 200:
        raise HTTPException(422, "growth must be 0-200 percent a month")
    return {"growth": growth, "roadmap": capacity.roadmap(growth), "model_vs_sim": capacity.model_vs_sim()}


@app.post("/api/propose")
def propose(body: ProposeIn, req: Request) -> dict:
    sc = _scenario(body.scenario)
    base = _run(sc, sim.DEFAULT)
    tuned = capacity.tune(sc)
    out = {"scenario": sc, "baseline": base,
           "code_tuner": {"tried": tuned["tried"], **({"plan": tuned["plan"], **tuned["result"]} if tuned["found"] else {})},
           "proposal": {"source": "code_tuner", "tier": "offline", "label": "grid search in code, no model called"}}
    if body.engine == "llm":
        r = llm.propose(sc, base, _visitor(req))
        if not r["ok"]:
            out["proposal"]["note"] = f"model unavailable ({r['error']}); showing the code tuner's plan"
        elif r["plan"] is None:
            out["proposal"]["note"] = f"model answer rejected: {'; '.join(r['errors'])}. Raw: {r['text'][:200]!r} (tier: {r['tier']}). Showing the code tuner's plan"
        else:
            out["model"] = _run(sc, r["plan"])
            out["proposal"] = {"source": "model", "tier": r["tier"], "label": r["label"], "raw": r["text"][:300]}
    return out


@app.post("/api/memo")
def memo(body: MemoIn, req: Request) -> dict:
    sc = _scenario(body.scenario)
    fs = capacity.findings(sc, body.growth)
    text = capacity.offline_memo(fs)
    ans = {"source": "offline", "tier": "offline", "label": "findings ranked and worded in code, no model called", "text": text, **capacity.verify_memo(text, fs)}
    if body.engine == "llm":
        r = llm.memo(fs, _visitor(req))
        if not r["ok"]:
            ans["note"] = f"model unavailable ({r['error']}); showing the code memo"
        elif r["valid"]:
            ans = {"source": "model", "tier": r["tier"], "label": r["label"], "text": r["text"], "valid": True, "reason": "", "lines": r["lines"]}
        else:
            ans["note"] = f"model memo rejected: {r['reason']}. Rejected text: {r['text'][:300]!r} (tier: {r['tier']}). Showing the code memo"
    return {"findings": [{k: f[k] for k in ("id", "kind", "pool", "text")} for f in fs], "memo": ans}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

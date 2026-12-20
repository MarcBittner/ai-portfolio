from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import cost, evals, reliability

app = FastAPI(title="research-llm-ops-desk")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/reliability/{scenario}")
def rel(scenario: str):
    if scenario not in reliability.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return reliability.simulate(scenario)


@app.get("/api/scenarios")
def scenarios():
    return {"reliability": {k: v["label"] for k, v in reliability.SCENARIOS.items()},
            "configs": {k: v["label"] for k, v in evals.CONFIGS.items()}}


@app.get("/api/eval/{candidate}")
def eval_gate(candidate: str):
    if candidate not in evals.CONFIGS:
        raise HTTPException(404, "unknown candidate")
    out = evals.gate(candidate)
    out["online"] = evals.online(candidate)
    return out


@app.get("/api/cost/{candidate}")
def cost_view(candidate: str, cache: bool = True, batch: bool = True):
    if candidate not in evals.CONFIGS:
        raise HTTPException(404, "unknown candidate")
    return cost.attribution(candidate, cache, batch)


@app.get("/api/selfhost")
def selfhost(gpu_usd_hour: float = 2.2, tokens_per_s: float = 2400, utilisation: float = 0.45, monthly_mtok: float = 1500,
             api_usd_per_mtok: float = 1.4, gpus: int = 1):
    if not (0 < utilisation <= 1) or gpus < 1 or tokens_per_s <= 0 or api_usd_per_mtok <= 0:
        raise HTTPException(422, "utilisation must be in (0,1], gpus >= 1, rates > 0")
    return cost.selfhost(gpu_usd_hour, tokens_per_s, utilisation, monthly_mtok, api_usd_per_mtok, gpus)

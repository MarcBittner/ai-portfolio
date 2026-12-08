"""FastAPI service: suite, run, compare, providers, health."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from agent_evals import __version__, llm
from agent_evals.bench import (
    LIVE_RUN_CAP,
    MAX_CONFIGS,
    MAX_K,
    MAX_STEPS_CHOICES,
    compare,
    default_configs,
    live_runs,
    run_config,
    select_tasks,
)
from agent_evals.metrics import PRICE_IN_PER_MTOK, PRICE_OUT_PER_MTOK
from agent_evals.models import CompareRequest, RunRequest
from agent_evals.suite import TASKS
from agent_evals.tools import DESCRIPTIONS, TOOL_NAMES

HERE = Path(__file__).parent
STATIC_DIR = HERE / "static"
FINDINGS = HERE / "data" / "findings.json"

app = FastAPI(title="agent-evals", version=__version__,
              description="Score agent trajectories, not just final answers.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tasks": len(TASKS),
            "tools": len(TOOL_NAMES), "ollama": llm.ollama_reachable()}


@app.get("/providers")
def providers() -> dict:
    out = llm.providers_status()
    out["axes"] = {"planner": ["rule", "llm"], "max_steps": list(MAX_STEPS_CHOICES),
                   "descriptions": ["terse", "rich"]}
    out["limits"] = {"max_configs": MAX_CONFIGS, "max_k": MAX_K,
                     "live_run_cap": LIVE_RUN_CAP}
    out["price_per_mtok"] = {"in": PRICE_IN_PER_MTOK, "out": PRICE_OUT_PER_MTOK}
    return out


@app.get("/suite")
def suite() -> dict:
    return {
        "tools": [{"name": n, "terse": DESCRIPTIONS["terse"][n],
                   "rich": DESCRIPTIONS["rich"][n]} for n in TOOL_NAMES],
        "tasks": [{
            "id": t.id, "category": t.category, "question": t.question,
            "check": {"kind": t.check_kind, "expected": t.expected, "tol": t.tol},
            "gold": [{"tool": g.tool, "args": g.args, "observation": g.observation}
                     for g in t.gold]} for t in TASKS],
    }


@app.get("/findings")
def findings() -> dict:
    return json.loads(FINDINGS.read_text(encoding="utf-8"))


@app.get("/default-configs")
def default_grid() -> dict:
    return {"configs": [{"planner": c.planner, "max_steps": c.max_steps,
                         "descriptions": c.descriptions} for c in default_configs()]}


def _guard_live(configs, task_ids, k, use_llm, provider):
    try:
        tasks = select_tasks(task_ids)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    n = live_runs(configs, tasks, k, use_llm, provider)
    if n > LIVE_RUN_CAP:
        raise HTTPException(
            status_code=422,
            detail=f"{n} live-model runs requested; the cap is {LIVE_RUN_CAP}. "
                   "Narrow task_ids or lower k.")


@app.post("/run")
def run(req: RunRequest) -> dict:
    cfg = req.config.to_config()
    _guard_live([cfg], req.task_ids, req.k, req.use_llm, req.provider)
    return run_config(cfg, k=req.k, seed=req.seed, task_ids=req.task_ids,
                      use_llm=req.use_llm, provider=req.provider, detail=req.detail)


@app.post("/compare")
def compare_configs(req: CompareRequest) -> dict:
    cfgs = [c.to_config() for c in req.configs] if req.configs else default_configs()
    if len({c.key() for c in cfgs}) != len(cfgs):
        raise HTTPException(status_code=422, detail="duplicate configs")
    _guard_live(cfgs, req.task_ids, req.k, req.use_llm, req.provider)
    board = compare(cfgs, k=req.k, seed=req.seed, task_ids=req.task_ids,
                    use_llm=req.use_llm, provider=req.provider, sort_by=req.sort_by)
    return {"n_configs": len(board), "k": req.k, "seed": req.seed,
            "sort_by": req.sort_by, "leaderboard": board}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

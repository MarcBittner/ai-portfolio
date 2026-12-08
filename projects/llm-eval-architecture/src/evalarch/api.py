import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from evalarch import __version__, llm
from evalarch.candidates import BASELINE, CANDIDATES
from evalarch.generate import SLICES, build_dataset, dataset_hash
from evalarch.harness import MODES, run_all
from evalarch.judges import JUDGES, MIN_AGREEMENT, MIN_KAPPA, JudgeUncalibrated, calibrate
from evalarch.registry import Registry

STATIC = Path(__file__).parent / "static"
GOLDEN_SEED = 7


class RunRequest(BaseModel):
    candidate: str = BASELINE
    judge: str = "rubric"
    seed: int = GOLDEN_SEED


class AllRequest(BaseModel):
    judge: str = "rubric"
    seed: int = GOLDEN_SEED


class ClusterRequest(BaseModel):
    run_id: int
    key: str


def visitor_id(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def create_app(db_path: str | None = None) -> FastAPI:
    reg = Registry(db_path or os.environ.get("EVALARCH_DB", ":memory:"))
    app = FastAPI(title="llm-eval-architecture", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/meta")
    def meta(seed: int = GOLDEN_SEED):
        ds = reg.dataset(seed)
        counts = {s: sum(1 for c in ds if c["slice"] == s) for s in (*SLICES, "regression")}
        return {
            "candidates": [{"name": c.name, "description": c.description, "baseline": c.name == BASELINE,
                            "latency_ms": c.latency_ms, "usd_per_1k": c.usd_per_1k} for c in CANDIDATES.values()],
            "judges": list(JUDGES), "golden_seed": GOLDEN_SEED, "seed": seed, "counts": {k: v for k, v in counts.items() if v},
            "dataset_hash": dataset_hash(ds)[:16], "n": len(ds), "modes": MODES,
            "gateway": bool(llm.gateway_url()), "thresholds": {"agreement": MIN_AGREEMENT, "kappa": MIN_KAPPA},
        }

    @app.get("/api/sample/{slice_name}")
    def sample(slice_name: str, seed: int = GOLDEN_SEED):
        rows = [c for c in build_dataset(seed) if c["slice"] == slice_name][:3]
        if not rows:
            raise HTTPException(404, "unknown slice")
        return rows

    @app.get("/api/calibration")
    def calibration(judge: str = "rubric"):
        if judge not in JUDGES:
            raise HTTPException(404, "unknown judge")
        return calibrate(judge)

    def _run_guard(fn):
        try:
            return fn()
        except JudgeUncalibrated as e:
            raise HTTPException(409, detail={"message": str(e), "calibration": {k: v for k, v in e.cal.items() if k != "disagreements"}}) from e

    @app.post("/api/run")
    def run(req: RunRequest):
        if req.candidate not in CANDIDATES or req.judge not in JUDGES:
            raise HTTPException(404, "unknown candidate or judge")
        return _run_guard(lambda: reg.record(req.candidate, req.judge, req.seed))

    @app.post("/api/run-all")
    def run_everything(req: AllRequest):
        if req.judge not in JUDGES:
            raise HTTPException(404, "unknown judge")
        cases = reg.dataset(req.seed)
        reports = _run_guard(lambda: run_all(cases, req.judge))
        return {"seed": req.seed, "n_cases": len(cases), "candidates": [
            {"candidate": r["candidate"], "pass_rate": r["overall"]["rate"], "slices": {k: v["rate"] for k, v in r["slices"].items()},
             "safety": r["safety"], "gate": r["gate"], "profile": r["profile"], "wall_ms": r["telemetry"]["harness_wall_ms"]} for r in reports]}

    @app.get("/api/runs")
    def runs():
        return {"runs": reg.list_runs()}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: int):
        r = reg.get(run_id)
        if r is None:
            raise HTTPException(404, "no such run")
        return r

    @app.get("/api/runs/{run_id}/verify")
    def verify(run_id: int):
        v = reg.verify(run_id)
        if v is None:
            raise HTTPException(404, "no such run")
        return v

    @app.post("/api/clusters/add")
    def add_cluster(req: ClusterRequest):
        added = reg.add_cluster(req.run_id, req.key)
        if added is None:
            raise HTTPException(404, "no such run")
        return {"added": added}

    @app.post("/api/judge/live")
    def live(request: Request):
        return llm.live_judge(visitor_id(request))

    return app


app = create_app()

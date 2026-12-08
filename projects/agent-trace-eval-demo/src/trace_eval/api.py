"""FastAPI service and UI for the trace-to-eval demo."""

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from trace_eval import __version__, llm
from trace_eval.agents import BASELINE, CANDIDATES, run_agent
from trace_eval.data import SLICES, build_pool
from trace_eval.judges import JUDGES, JudgeNotCalibrated, calibrate
from trace_eval.patterns import mine
from trace_eval.registry import Registry
from trace_eval.scorers import score

STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    candidate: str = BASELINE
    judge: str = "rule-judge"


@lru_cache(maxsize=1)
def production() -> list[tuple[dict, dict, dict]]:
    return [(c, t, score(t, c)) for c in build_pool() for t in [run_agent(BASELINE, c)]]


def _brief(c: dict, t: dict, s: dict) -> dict:
    return {
        "id": c["id"],
        "slice": c["slice"],
        "user": c["user"],
        "passed": s["passed"],
        "failed": s["failed"],
        "latency_ms": t["latency_ms"],
        "cost_usd": t["cost_usd"],
        "tool_calls": t["tool_calls"],
    }


def create_app(db_path: str | None = None) -> FastAPI:
    if db_path is None:
        data_dir = os.environ.get("DATA_DIR")
        db_path = os.path.join(data_dir, "registry.db") if data_dir else ":memory:"
        if data_dir:
            os.makedirs(data_dir, exist_ok=True)
            if os.path.exists(db_path):
                os.remove(db_path)
    reg = Registry(db_path)
    app = FastAPI(title="agent-trace-eval-demo", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "eval_cases": len(reg.cases())}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/traces")
    def traces(slice: str | None = None, failed: bool = False):
        rows = [
            _brief(c, t, s)
            for c, t, s in production()
            if (slice is None or c["slice"] == slice) and (not failed or not s["passed"])
        ]
        return {"total": len(production()), "slices": SLICES, "traces": rows}

    @app.get("/api/traces/{case_id}")
    def trace(case_id: str):
        for c, t, s in production():
            if c["id"] == case_id:
                return {"case": c, "trace": t, "score": s}
        raise HTTPException(404, "no such trace")

    @app.get("/api/patterns")
    def patterns():
        in_eval = {c["id"] for c in reg.cases()}
        out = mine(production())
        for p in out:
            p["in_eval"] = sum(i in in_eval for i in p["case_ids"])
        return {"failing": sum(not s["passed"] for _, _, s in production()), "patterns": out}

    def _pattern(mode: str) -> dict:
        p = next((p for p in mine(production()) if p["mode"] == mode), None)
        if not p:
            raise HTTPException(404, "no such pattern")
        return p

    @app.post("/api/patterns/{mode}/to-eval")
    def to_eval(mode: str):
        p = _pattern(mode)
        added = reg.add_pattern(mode, p["case_ids"])
        return {"added": added, "eval_cases": len(reg.cases())}

    @app.post("/api/patterns/{mode}/explain")
    def explain(mode: str, request: Request):
        p = _pattern(mode)
        case = next((c, t) for c, t, s in production() if c["id"] == p["case_ids"][0])
        steps = " -> ".join(
            s["name"] + (f"[{s['error']}]" if s.get("error") else "") for s in case[1]["spans"]
        )
        summary = (
            f"Support agent. Request: {case[0]['user']} Steps: {steps}. Answer: {case[1]['answer']} "
            f"Check failed: {p['example']} Failure pattern: {p['title']}. {p['description']}"
        )
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        out = llm.explain(summary, visitor.split(",")[0].strip())
        if out["text"] and not llm.on_topic(out["text"], f"{p['title']} {p['description']}"):
            note = "The model's answer was off topic and is not shown."
            out = {**out, "text": "", "label": f"{note} {out['label']}"}
        return {"mode": mode, "model": out}

    @app.get("/api/dataset")
    def dataset():
        cases = reg.cases()
        slices: dict[str, int] = {}
        origins: dict[str, int] = {}
        for c in cases:
            slices[c["slice"]] = slices.get(c["slice"], 0) + 1
            origins[c["origin"]] = origins.get(c["origin"], 0) + 1
        return {
            "n": len(cases),
            "slices": slices,
            "origins": origins,
            "judges": JUDGES,
            "candidates": [
                {"name": k, "description": v["description"], "baseline": k == BASELINE, "model": v["model"]}
                for k, v in CANDIDATES.items()
            ],
            "gateway_configured": bool(llm.gateway_url()),
        }

    @app.get("/api/audit")
    def audit(judge: str = "rule-judge"):
        if judge not in JUDGES:
            raise HTTPException(400, f"unknown judge; valid: {list(JUDGES)}")
        return calibrate(judge)

    @app.post("/api/run")
    def run(req: RunRequest):
        if req.candidate not in CANDIDATES:
            raise HTTPException(400, f"unknown candidate; valid: {sorted(CANDIDATES)}")
        if req.judge not in JUDGES:
            raise HTTPException(400, f"unknown judge; valid: {list(JUDGES)}")
        try:
            return reg.record(req.candidate, req.judge)
        except JudgeNotCalibrated as e:
            raise HTTPException(
                409,
                detail={
                    "error": "judge_not_calibrated",
                    "message": str(e),
                    "audit": {k: v for k, v in e.audit.items() if k != "disagreements"},
                },
            ) from e

    @app.get("/api/runs")
    def runs():
        return {"runs": reg.list_runs()}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: int):
        r = reg.get(run_id)
        if not r:
            raise HTTPException(404, "no such run")
        return r

    @app.get("/api/runs/{run_id}/verify")
    def verify(run_id: int):
        v = reg.verify(run_id)
        if not v:
            raise HTTPException(404, "no such run")
        return v

    @app.get("/api/runs/{run_id}/cases/{case_id}")
    def run_case(run_id: int, case_id: str):
        r = reg.get(run_id)
        case = next((c for c in reg.cases() if c["id"] == case_id), None)
        if not r or not case:
            raise HTTPException(404, "no such run or case")
        t = run_agent(r["candidate"], case)
        return {"candidate": r["candidate"], "case": case, "trace": t, "score": score(t, case)}

    return app


app = create_app()

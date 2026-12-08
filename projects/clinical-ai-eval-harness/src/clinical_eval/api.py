"""FastAPI service and UI for the clinical evaluation harness."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from clinical_eval import __version__, llm
from clinical_eval.candidates import BASELINE, CANDIDATES, predict
from clinical_eval.data import LABELS
from clinical_eval.decue import decue_parts, leak_audit
from clinical_eval.evaluate import case_parts
from clinical_eval.graders import JUDGES, GraderNotCalibrated, calibrate, rubric_judge
from clinical_eval.registry import Registry

STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    candidate: str = BASELINE
    judge: str = "rubric-judge"
    decue: bool = True


class ClusterRequest(BaseModel):
    run_id: int
    mode: str


class LiveRequest(BaseModel):
    case_id: str
    candidate: str = BASELINE


def create_app(db_path: str | None = None) -> FastAPI:
    if db_path is None:
        data_dir = os.environ.get("DATA_DIR")
        db_path = os.path.join(data_dir, "registry.db") if data_dir else ":memory:"
        if data_dir:
            os.makedirs(data_dir, exist_ok=True)
            if os.path.exists(db_path):
                os.remove(db_path)
    reg = Registry(db_path)
    reg.record(BASELINE, "rubric-judge", True)
    app = FastAPI(title="clinical-ai-eval-harness", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "cases": len(reg.cases())}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/dataset")
    def dataset():
        cases = reg.cases()
        slices: dict[str, dict] = {}
        for c in cases:
            s = slices.setdefault(c.slice, {"n": 0, "contested": 0})
            s["n"] += 1
            s["contested"] += c.contested
        return {
            "n": len(cases),
            "labels": LABELS,
            "slices": slices,
            "candidates": [
                {"name": c.name, "description": c.description, "baseline": c.name == BASELINE}
                for c in CANDIDATES.values()
            ],
            "judges": JUDGES,
            "leak_audit": leak_audit(cases),
            "gateway_configured": bool(llm.gateway_url()),
        }

    @app.get("/api/cases/{case_id}")
    def case(case_id: str):
        c = next((c for c in reg.cases() if c.id == case_id), None)
        if not c:
            raise HTTPException(404, "no such case")
        return {
            "id": c.id,
            "slice": c.slice,
            "note": c.note,
            "scan": c.scan,
            "audio": c.audio,
            "gold": c.gold,
            "panel": c.panel,
            "contested": c.contested,
            "traits": c.traits,
        }

    @app.get("/api/audit")
    def audit(judge: str = "rubric-judge"):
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
            return reg.record(req.candidate, req.judge, req.decue)
        except GraderNotCalibrated as e:
            raise HTTPException(
                409,
                detail={
                    "error": "grader_not_calibrated",
                    "message": str(e),
                    "audit": {k: v for k, v in e.audit.items() if k != "disagreements"},
                },
            ) from e

    @app.get("/api/runs")
    def runs():
        return {"runs": reg.list_runs(), "chain": reg.verify_chain()}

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

    @app.post("/api/clusters/add")
    def add_cluster(req: ClusterRequest):
        report = reg.get(req.run_id)
        if not report:
            raise HTTPException(404, "no such run")
        try:
            added = reg.add_regression_cases(report, req.mode)
        except KeyError:
            raise HTTPException(404, "no such cluster in that run") from None
        return {"added": added, "cases_now": len(reg.cases())}

    @app.post("/api/judge/live")
    def judge_live(req: LiveRequest, request: Request):
        c = next((c for c in reg.cases() if c.id == req.case_id), None)
        if not c or req.candidate not in CANDIDATES:
            raise HTTPException(404, "no such case or candidate")
        parts = decue_parts(case_parts(c, True))
        record = "\n".join(v for v in parts.values() if v)
        label, evidence = predict(req.candidate, parts)
        offline, why = rubric_judge(record, label, evidence)
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        return {
            "case_id": c.id,
            "label": label,
            "evidence": evidence,
            "rubric": {"supported": offline, "reason": why},
            "model": llm.live_judge(record, label, evidence, visitor.split(",")[0].strip()),
        }

    return app


app = create_app()

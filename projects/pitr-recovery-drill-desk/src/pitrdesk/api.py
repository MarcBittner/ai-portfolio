"""FastAPI service: plan a restore, check recovery objectives, audit approved drills."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from pitrdesk import __version__, catalog, evaluate, llm, narrate, planner, policy
from pitrdesk.catalog import SCENARIOS, iso

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="pitr-recovery-drill-desk", version=__version__)
_audit: list[dict] = []
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _sc(sid: str):
    if sid not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {sid!r}")
    return SCENARIOS[sid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS),
            "gateway": llm.configured()}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s.id, "title": s.title, "blurb": s.blurb, "guided": s.guided,
             "incident": s.incident, "db_gb": s.db_gb, "rpo_s": s.rpo_s, "rto_min": s.rto_min}
            for s in SCENARIOS.values()]


def _catalog_view(cat: catalog.Catalog) -> dict:
    return {"now": iso(cat.now), "db_gb": cat.db_gb, "jobs": cat.jobs,
            "backups": [{**b, "start_iso": iso(b["start"])} for b in cat.backups],
            "wal": {"first": cat.first_seq, "last": cat.last_seq,
                    "first_iso": iso(cat.base), "last_iso": iso(cat.seg_time(cat.last_seq + 1)),
                    "missing": [{"seq": s, "iso": iso(cat.seg_time(s))} for s in cat.missing]}}


class PlanReq(BaseModel):
    scenario: str
    seed: int = 0


@app.post("/api/plan")
def plan(req: PlanReq) -> dict:
    sc = _sc(req.scenario)
    cat = catalog.build(req.scenario, req.seed % 1000)
    p = planner.plan(cat, sc.rto_min)
    return {"scenario": req.scenario, "incident": sc.incident, "catalog": _catalog_view(cat),
            "plan": p, "summary": {"text": narrate.rules_summary(p, sc.incident),
                                   "source": "rules", "model": "", "note": ""}}


@app.post("/api/summary")
def summary(req: PlanReq, request: Request) -> dict:
    sc = _sc(req.scenario)
    cat = catalog.build(req.scenario, req.seed % 1000)
    p = planner.plan(cat, sc.rto_min)
    return narrate.summary(p, sc.incident, _visitor(request))


class PolicyReq(PlanReq):
    rpo_s: int | None = None
    rto_min: int | None = None
    model: bool = False


@app.post("/api/policy")
def policy_check(req: PolicyReq, request: Request) -> dict:
    sc = _sc(req.scenario)
    rpo_s = min(max(req.rpo_s or sc.rpo_s, 30), 86400)
    rto_min = min(max(req.rto_min or sc.rto_min, 10), 10080)
    cat = catalog.build(req.scenario, req.seed % 1000)
    current = {**policy.DEFAULT, "restore_jobs": cat.jobs}
    ev = policy.evaluate(cat.db_gb, current, rpo_s, rto_min)
    if ev["rpo_ok"] and ev["rto_ok"]:
        prop = {"settings": current, "source": "rules", "model": "",
                "note": "current settings already meet both objectives; nothing to change"}
    else:
        prop = narrate.propose_settings(cat.db_gb, rpo_s, rto_min, current, _visitor(request),
                                        use_model=req.model)
    after = (policy.evaluate(cat.db_gb, prop["settings"], rpo_s, rto_min)
             if prop["settings"] else None)
    return {"objectives": {"rpo_s": rpo_s, "rto_min": rto_min, "db_gb": cat.db_gb},
            "current": current, "current_eval": ev, "proposal": prop, "after_eval": after}


class ApproveReq(BaseModel):
    scenario: str
    seed: int = 0
    kind: str


@app.post("/api/approve")
def approve(req: ApproveReq) -> dict:
    _sc(req.scenario)
    if req.kind not in ("restore-drill", "settings-change"):
        raise HTTPException(422, "kind must be restore-drill or settings-change")
    entry = {"at": int(time.time()), "scenario": req.scenario, "kind": req.kind,
             "actor": "visitor", "status": "recorded (simulated, nothing was executed)"}
    _audit.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval_cache:
        _eval_cache.update(evaluate.run())
    return _eval_cache


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

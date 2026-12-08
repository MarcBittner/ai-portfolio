"""FastAPI service: lifecycle runs, red-team suite, scored eval, audit log, onboarding, previews."""

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from sandbox_lifecycle import __version__, evals, onboarding, redteam, repos
from sandbox_lifecycle.lifecycle import Orchestrator
from sandbox_lifecycle.sandbox import CONTROLS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-sandbox-lifecycle", version=__version__)
orch = Orchestrator()
pool = ThreadPoolExecutor(max_workers=4)
_heavy = threading.BoundedSemaphore(1)


class RunRequest(BaseModel):
    job: str
    banner: str = Field(default="", max_length=80)
    live: bool = True


class ReviewRequest(BaseModel):
    decision: str


class Toggle(BaseModel):
    disable: list[str] = []


class Onboard(BaseModel):
    token: str
    definition: dict
    clicks: int = 0


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _controls(names: list[str]) -> tuple[str, ...]:
    bad = [n for n in names if n not in CONTROLS]
    if bad:
        raise HTTPException(422, f"unknown control: {bad[0]}")
    return tuple(names)


def _get(run_id: str):
    run = orch.runs.get(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "runs": len(orch.runs), "audit_entries": len(orch.audit.entries())}


@app.get("/api/jobs")
def jobs() -> dict:
    return {"jobs": [j.__dict__ for j in repos.JOBS], "templates": repos.TEMPLATES,
            "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/runs")
def create_run(req: RunRequest, request: Request) -> dict:
    if req.job not in repos.BY_ID:
        raise HTTPException(422, "unknown job")
    orch.reap()
    run = orch.create(req.job, req.banner)
    pool.submit(orch.execute, run, req.banner, req.live, _visitor(request))
    return run.public()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    orch.reap()
    return _get(run_id).public()


@app.post("/api/runs/{run_id}/review")
def review(run_id: str, req: ReviewRequest) -> dict:
    if req.decision not in ("approve", "reject"):
        raise HTTPException(422, "decision must be approve or reject")
    try:
        return orch.review(_get(run_id), req.decision).public()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/runs/{run_id}/audit")
def run_audit(run_id: str) -> dict:
    _get(run_id)
    return {"entries": orch.audit.entries(run_id)}


@app.get("/preview/{run_id}/", response_class=HTMLResponse)
def preview(run_id: str) -> HTMLResponse:
    orch.reap()
    run = orch.runs.get(run_id)
    if not run:
        raise HTTPException(404, "no such preview")
    if not run.preview_html:
        raise HTTPException(410, "this preview was retired")
    return HTMLResponse(run.preview_html, headers={
        "content-security-policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
        "cache-control": "no-store"})


@app.post("/api/redteam")
def red_team(req: Toggle) -> dict:
    if not _heavy.acquire(timeout=30):
        raise HTTPException(429, "another suite is running")
    try:
        return redteam.run_suite(orch, _controls(req.disable))
    finally:
        _heavy.release()


@app.post("/api/eval")
def eval_run(req: Toggle) -> dict:
    if not _heavy.acquire(timeout=30):
        raise HTTPException(429, "another suite is running")
    try:
        return evals.score(orch, _controls(req.disable))
    finally:
        _heavy.release()


@app.get("/api/audit")
def audit(limit: int = 60) -> dict:
    entries = orch.audit.entries()
    return {"entries": entries[-max(1, min(limit, 300)):], **orch.audit.verify(), "total": len(entries)}


@app.post("/api/audit/tamper-check")
def tamper() -> dict:
    return orch.audit.tamper_check()


@app.post("/api/onboard/start")
def onboard_start() -> dict:
    return onboarding.start()


@app.post("/api/onboard/validate")
def onboard_validate(body: dict) -> dict:
    errs = onboarding.validate(body.get("definition", {}))
    return {"ok": not errs, "errors": errs}


@app.post("/api/onboard/finish")
def onboard_finish(req: Onboard) -> dict:
    errs = onboarding.validate(req.definition)
    if errs:
        raise HTTPException(422, "; ".join(errs))
    if not _heavy.acquire(timeout=30):
        raise HTTPException(429, "another suite is running")
    try:
        run = orch.create("benign", "Welcome back", template=req.definition["template"],
                          limits=onboarding.limits_of(req.definition))
        orch.audit.append(run.id, "onboard.definition", {"definition": req.definition})
        orch.execute(run, "Welcome back", live=False)
    finally:
        _heavy.release()
    seconds = onboarding.elapsed(req.token)
    orch.audit.append(run.id, "onboard.timed", {"seconds": seconds, "clicks": req.clicks})
    return {"seconds": seconds, "clicks": req.clicks, "run": run.public(), "scored": run.verdict == "preview_ready"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


def _reaper() -> None:
    while True:
        time.sleep(30)
        orch.reap()


threading.Thread(target=_reaper, daemon=True).start()

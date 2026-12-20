from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ledger import __version__, agents, policy, runs

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="coding-agent-approval-ledger", version=__version__)
_runs: dict[str, dict] = {}


class NewRun(BaseModel):
    provider: str


class Decision(BaseModel):
    approve: bool
    reviewer: str
    reason: str


def _run(rid: str) -> dict:
    if rid not in _runs:
        raise HTTPException(404, "unknown run")
    return _runs[rid]


def _view(r: dict) -> dict:
    return {k: r[k] for k in ("id", "label", "task", "status", "steps", "prompts", "gate", "merge", "deps")} | {"files": sorted(r["workspace"]), "chain": runs.verify(r["log"]), "log": r["log"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "providers": list(agents.PROVIDERS)}


@app.get("/api/meta")
def meta() -> dict:
    return {"task": agents.TASK, "providers": [{"id": k, "label": v["label"]} for k, v in agents.PROVIDERS.items()], "approved_packages": sorted(policy.APPROVED_PACKAGES), "shell_allow": list(policy.SHELL_ALLOW)}


@app.post("/api/runs")
def create(body: NewRun) -> dict:
    if body.provider not in agents.PROVIDERS:
        raise HTTPException(422, "unknown provider")
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    r = runs.new(body.provider)
    _runs[r["id"]] = r
    return _view(r)


@app.get("/api/runs/{rid}")
def get(rid: str) -> dict:
    return _view(_run(rid))


@app.post("/api/runs/{rid}/steps/{step}/decision")
def decide(rid: str, step: int, body: Decision) -> dict:
    r = _run(rid)
    try:
        runs.decide(r, step, body.approve, body.reviewer, body.reason)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return _view(r)


@app.get("/api/runs/{rid}/verify")
def verify(rid: str, tamper: int | None = None) -> dict:
    r = _run(rid)
    return runs.verify(runs.tampered(r["log"], tamper) if tamper is not None else r["log"])


@app.get("/api/runs/{rid}/evidence")
def evidence(rid: str) -> dict:
    return runs.evidence(_run(rid))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import changes, controls, llm
from .render import APP, ENVIRONMENTS, render

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="restricted-network-control-evidence", docs_url=None, redoc_url=None)


def _files(env: str, change: str) -> dict[str, str]:
    if env not in ENVIRONMENTS:
        raise HTTPException(404, "unknown environment")
    if change and change not in changes.CHANGES:
        raise HTTPException(404, "unknown change")
    return changes.propose(env, change) if change else render(env)


@app.get("/health")
def health():
    return {"status": "ok", "environments": len(ENVIRONMENTS), "controls": len(controls.CONTROLS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"app": APP,
            "environments": [vars(e) for e in ENVIRONMENTS.values()],
            "changes": [{"id": k, "text": v[0]} for k, v in changes.CHANGES.items()],
            "targets": [{"id": k, "label": v[3]} for k, v in changes.TARGETS.items()]}


@app.get("/api/build")
def build(env: str = "il5", change: str = ""):
    files = _files(env, change)
    return {"files": files, "report": controls.report(env, files)}


@app.get("/api/connect")
def connect(target: str, env: str = "il5", change: str = ""):
    if target not in changes.TARGETS:
        raise HTTPException(404, "unknown target")
    return changes.connect(env, _files(env, change), target)


@app.get("/api/answer")
def answer(control: str, request: Request, env: str = "il5", change: str = ""):
    report = controls.report(env, _files(env, change))
    row = next((r for r in report["controls"] if r["id"] == control), None)
    if row is None:
        raise HTTPException(404, "unknown control")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return {**llm.answer(row, report["title"], visitor), "evidence": row["evidence"], "result": row["result"]}

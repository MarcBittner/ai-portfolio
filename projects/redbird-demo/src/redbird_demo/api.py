from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse

from . import engine, fixtures, targets
from .service import Session, plan_for, store

app = FastAPI(title="Release console for a workflow runner (synthetic demo)")
INDEX = Path(__file__).parent / "static" / "index.html"
COOKIE = "rb_sid"
FILES = {
    "release.yml": "github-actions/release.yml",
    "main.tf": "terraform/modules/runner/main.tf",
    "variables.tf": "terraform/modules/runner/variables.tf",
    "cloud.tfvars": "terraform/variants/cloud.tfvars",
    "private-vpc.tfvars": "terraform/variants/private-vpc.tfvars",
    "on-prem.tfvars": "terraform/variants/on-prem.tfvars",
    "plan.json": "terraform/plan.json",
}


def session(response: Response, rb_sid: str | None = Cookie(default=None)) -> Session:
    sid, s = store.get(rb_sid)
    if sid != rb_sid:
        response.set_cookie(COOKIE, sid, httponly=True, samesite="lax")
    return s

SessionDep = Annotated[Session, Depends(session)]


def _release(rid: str) -> dict:
    r = fixtures.release(rid)
    if r is None:
        raise HTTPException(404, "unknown release")
    return r


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "releases": len(fixtures.RELEASES), "runs": len(fixtures.RUNS)}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return INDEX.read_text()


@app.get("/api/overview")
def overview(s: SessionDep) -> dict:
    return {
        "mode": "synthetic", "live": s.live,
        "releases": [s.release_view(r) for r in fixtures.RELEASES],
        "history": s.history[-8:],
    }


@app.get("/api/plan")
def get_plan(s: SessionDep, release: str | None = None) -> dict:
    return plan_for(release)


@app.get("/api/releases/{rid}/determinism")
def determinism(rid: str, s: SessionDep) -> dict:
    _release(rid)
    d = s.determinism(rid)
    return {"release": rid, "baseline": s.live, **d}


@app.get("/api/releases/{rid}/slo")
def release_slo(rid: str, s: SessionDep) -> dict:
    _release(rid)
    return {"release": rid, **s.slo(rid)}


@app.post("/api/releases/{rid}/promote")
def promote(rid: str, response: Response, s: SessionDep) -> dict:
    code, body = s.promote(rid)
    response.status_code = code
    return body


@app.get("/api/targets")
def get_targets(s: SessionDep) -> dict:
    return {"module": "modules/runner", "variants": [targets.report(v) for v in targets.VARIANTS]}


@app.get("/api/files")
def files(s: SessionDep) -> dict:
    return {"files": list(FILES)}


@app.get("/api/files/{name}")
def file(name: str, s: SessionDep) -> dict:
    if name not in FILES:
        raise HTTPException(404, "unknown file")
    return {"name": name, "path": "deploy/" + FILES[name], "text": (targets.DEPLOY_DIR / FILES[name]).read_text()}


@app.post("/api/reset")
def reset(s: SessionDep) -> dict:
    s.reset()
    return {"reset": True, "live": s.live}


@app.get("/api/engine")
def engine_info() -> dict:
    return {"steps": engine.STEPS, "tier": "Rules engine (no model)"}

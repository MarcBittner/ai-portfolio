from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import data, residency, rollout, summary

HERE = Path(__file__).parent
STATIC = HERE / "static"
FILES = HERE / "files"
MAX_SESSIONS = 500

app = FastAPI(title="Fleet health and staged release console (synthetic data)")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_sessions: OrderedDict[str, dict] = OrderedDict()


def _fresh() -> dict:
    return {"rollout": None, "clips": residency.seed_clips()}


def session(sid: str | None) -> dict:
    key = sid or "anon"
    if key not in _sessions:
        _sessions[key] = _fresh()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    else:
        _sessions.move_to_end(key)
    return _sessions[key]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/reset")
def reset(x_session_id: str | None = Header(default=None)) -> dict:
    _sessions[x_session_id or "anon"] = _fresh()
    return {"reset": True}


@app.get("/api/fleet")
def fleet() -> dict:
    return {
        "synthetic": True,
        "slo": {"target": data.SLO_TARGET, "latency_ms": data.LATENCY_SLO_MS, "window": "7 days"},
        "sites": [data.site_summary(s) for s in data.SITES],
        "regions": data.region_slo(),
        "faults": data.FAULTS,
    }


@app.get("/api/fleet/sites/{site_id}")
def site(site_id: str) -> dict:
    s = data.SITE_BY_ID.get(site_id)
    if s is None:
        raise HTTPException(404, "unknown site")
    return data.site_detail(s)


class StartBody(BaseModel):
    release: str = "v2.14"


@app.get("/api/rollout")
def rollout_state(x_session_id: str | None = Header(default=None)) -> dict:
    st = session(x_session_id)["rollout"]
    return {
        "releases": [{"release": r, "build": v["build"]} for r, v in rollout.RELEASES.items()],
        "previous": rollout.PREVIOUS,
        "state": st,
    }


@app.post("/api/rollout/start")
def rollout_start(body: StartBody, x_session_id: str | None = Header(default=None)) -> dict:
    try:
        st = rollout.run_rollout(body.release)
    except KeyError:
        raise HTTPException(404, "unknown release") from None
    session(x_session_id)["rollout"] = st
    return st


@app.post("/api/rollout/summary")
def rollout_summary(x_session_id: str | None = Header(default=None)) -> dict:
    st = session(x_session_id)["rollout"]
    if st is None or st["status"] != "halted_rolled_back":
        raise HTTPException(409, "no halted rollout to summarise")
    return {**summary.summarize(st), "decided_by": "gate function evaluate_gate()"}


@app.get("/api/residency")
def residency_state(x_session_id: str | None = Header(default=None)) -> dict:
    return residency.check(session(x_session_id)["clips"])


@app.post("/api/residency/misplace")
def residency_misplace(x_session_id: str | None = Header(default=None)) -> dict:
    s = session(x_session_id)
    residency.misplace_eu_clip(s["clips"])
    return residency.check(s["clips"])


@app.get("/api/cost")
def cost() -> dict:
    return data.COST


@app.get("/api/files")
def files() -> dict:
    return {
        "terraform": (FILES / "main.tf").read_text(),
        "workflow": (FILES / "release.yml").read_text(),
        "note": "Shown for review; never applied by this demo.",
    }

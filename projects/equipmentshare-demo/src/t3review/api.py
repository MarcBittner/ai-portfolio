"""FastAPI service: org view, team drill, target checks, adoption and the printable export. State is per visitor and in memory."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from t3review import __version__, clock, evaluate, export, metrics, proposals, seed, state
from t3review.metrics import Rejected

STATIC = Path(__file__).parent / "static"
COOKIE = "t3sid"
app = FastAPI(title="equipmentshare-demo", version=__version__)
_eval: dict = {}


def _session(request: Request, response: Response) -> dict:
    sid, sess = state.get(request.cookies.get(COOKIE))
    response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=6 * 3600)
    return sess


def _team(team_id: str) -> dict:
    if team_id not in seed.BY_ID:
        raise HTTPException(404, f"unknown team {team_id!r}")
    return seed.BY_ID[team_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "teams": len(seed.TEAMS), "prs": sum(len(v) for v in seed.HISTORY.values())}


@app.get("/api/meta")
def meta() -> dict:
    return {"stage_labels": metrics.STAGE_LABEL, "metric_labels": metrics.METRIC_LABEL, "zone_labels": clock.ZONE_LABEL, "window_end": clock.iso(seed.WEEKS * clock.WEEK),
            "now": clock.iso(clock.NOW), "notice": "Synthetic data for four invented teams. No real EquipmentShare data."}


@app.get("/api/org")
def org(request: Request, response: Response) -> dict:
    sess = _session(request, response)
    out = metrics.org_view()
    for t in out["teams"]:
        t["adopted"] = t["id"] in sess["adopted"]
    out["audit_count"] = len(sess["audit"])
    return out


@app.get("/api/teams/{team_id}")
def team(team_id: str, request: Request, response: Response) -> dict:
    _team(team_id)
    sess = _session(request, response)
    out = metrics.team_view(team_id)
    out["adopted"] = sess["adopted"].get(team_id)
    out["bad_proposals"] = [{"id": b["id"], "title": b["title"]} for b in proposals.bad_for(team_id)]
    return out


class CheckReq(BaseModel):
    bad_id: str | None = None
    proposal: dict[str, Any] | None = None


@app.post("/api/teams/{team_id}/check")
def check(team_id: str, req: CheckReq) -> dict:
    _team(team_id)
    m = metrics.measure(seed.HISTORY[team_id])
    if req.bad_id:
        bad = next((b for b in proposals.bad_for(team_id) if b["id"] == req.bad_id), None)
        if not bad:
            raise HTTPException(404, "unknown proposal")
        prop, title = bad["proposal"], bad["title"]
    elif req.proposal is not None:
        prop, title = req.proposal, "Your proposal"
    else:
        raise HTTPException(422, "send bad_id or proposal")
    try:
        result = metrics.verify(m, prop)
    except Rejected as exc:
        return {"title": title, "accepted": False, "reason": str(exc), "proposal": prop}
    return {"title": title, "accepted": True, "reason": "", "proposal": prop, "checks": result["checks"]}


class AdoptReq(BaseModel):
    rota: str | None = None


@app.post("/api/teams/{team_id}/adopt")
def adopt(team_id: str, req: AdoptReq, request: Request, response: Response) -> dict:
    _team(team_id)
    sess = _session(request, response)
    v = metrics.team_view(team_id)
    if not v["proposal"]:
        raise HTTPException(404, "nothing to adopt: " + (v["abstain"] or ""))
    if team_id in sess["adopted"]:
        raise HTTPException(409, "already adopted")
    if req.rota is not None and req.rota not in clock.ZONES:
        raise HTTPException(422, "unknown rota zone")
    prop = v["proposal"]["proposal"]
    entry = {"at": state.stamp(), "team": team_id, "decision": "adopted", "simulated": True, "bottleneck": prop["bottleneck"], "targets": prop["targets"], "rota": req.rota}
    sess["adopted"][team_id] = entry
    sess["audit"].append(entry)
    return entry


@app.post("/api/reset")
def reset(request: Request, response: Response) -> dict:
    sid, _ = state.get(request.cookies.get(COOKIE))
    state.reset(sid)
    response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=6 * 3600)
    return {"reset": True}


@app.get("/api/audit")
def audit(request: Request, response: Response) -> list[dict]:
    return _session(request, response)["audit"][-50:]


@app.get("/api/export")
def export_json(request: Request) -> dict:
    return export.build(state.peek(request.cookies.get(COOKIE))["adopted"])


@app.get("/export", response_class=HTMLResponse)
def export_page(request: Request) -> str:
    return export.render(export.build(state.peek(request.cookies.get(COOKIE))["adopted"]))


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index(request: Request) -> FileResponse:
    resp = FileResponse(STATIC / "index.html")
    sid, _ = state.get(request.cookies.get(COOKIE))
    resp.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=6 * 3600)
    return resp

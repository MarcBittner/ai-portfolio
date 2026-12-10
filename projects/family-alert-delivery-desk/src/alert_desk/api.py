from __future__ import annotations

import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, evaluate, planner, sim

app = FastAPI(title="Family alert delivery desk")
STATIC = Path(__file__).parent / "static"
audit: deque[dict] = deque(maxlen=200)
calls: dict[str, deque[float]] = {}


class Plan(BaseModel):
    scenario: str
    changes: list[str] = Field(default_factory=list, max_length=8)


def check(scenario: str, changes: list[str] | None = None) -> None:
    if scenario not in sim.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    if changes and any(c not in sim.CHANGES for c in changes):
        raise HTTPException(422, "unknown change")


def limit(request: Request) -> str:
    who = request.headers.get("x-forwarded-for", "local").split(",")[-1].strip()
    if len(calls) > 2000:
        calls.clear()
    q = calls.setdefault(who, deque())
    now = time.monotonic()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= 10:
        raise HTTPException(429, "too many model requests, wait a minute")
    q.append(now)
    return who


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {
        "scenarios": [{"id": s.id, "title": s.title, "story": s.story, "message": s.message}
                      for s in sim.SCENARIOS.values()],
        "changes": sim.CHANGES,
        "families": sim.FAMILIES,
    }


@app.post("/api/simulate")
def simulate(p: Plan) -> dict:
    check(p.scenario, p.changes)
    res = sim.run(p.scenario, frozenset(p.changes))
    arrived = sorted(t for t in res.delivered_at if t is not None)
    s = sim.summary(res)
    curve, j = [], 0
    for t in range(0, sim.HORIZON + 1, 3):
        while j < len(arrived) and arrived[j] <= t:
            j += 1
        curve.append(round(100 * min(j, s["reachable"]) / s["reachable"], 1))
    return {"summary": s, "curve": curve,
            "depth": [res.depth[t] for t in range(0, sim.HORIZON, 3)],
            "deadline_s": sim.DEADLINE * sim.TICK_S, "horizon_s": sim.HORIZON * sim.TICK_S}


@app.post("/api/families")
def family_list(p: Plan, status: str = "problem", q: str = "") -> dict:
    check(p.scenario, p.changes)
    res = sim.run(p.scenario, frozenset(p.changes))
    needle = q.strip().lower()
    rows, total = [], 0
    for i, f in enumerate(sim.families(1)):
        st = sim.status_of(res, i, f)
        if status == "problem" and st == "on_time":
            continue
        if status not in ("problem", "all") and st != status:
            continue
        if needle and needle not in f"{f.id} {f.name} {f.school} {f.language}".lower():
            continue
        total += 1
        if len(rows) < 40:
            at = res.delivered_at[i]
            rows.append({
                "id": f.id, "name": f.name, "school": f.school, "language": f.language,
                "allowed": f.allowed, "status": st,
                "delivered": sim.clock(at) if at else None,
                "steps": [{"at": sim.clock(t), "channel": c, "what": w}
                          for t, c, w in res.log[i]],
            })
    return {"total": total, "rows": rows}


@app.get("/api/recommend/{scenario}")
def recommend(scenario: str) -> dict:
    check(scenario)
    return planner.recommend(scenario)


@app.post("/api/propose")
def propose(p: Plan, request: Request) -> dict:
    check(p.scenario)
    return ai.propose(p.scenario, limit(request))


@app.post("/api/brief")
def brief(p: Plan, request: Request) -> dict:
    check(p.scenario)
    return ai.brief(p.scenario, limit(request))


@app.post("/api/approve")
def approve(p: Plan) -> dict:
    check(p.scenario, p.changes)
    j = planner.judge(p.scenario, p.changes)
    if j["verdict"] == "rejected":
        raise HTTPException(409, "blocked: " + j["why"])
    audit.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()),
                  "scenario": sim.SCENARIOS[p.scenario].title, "changes": j["changes"],
                  "on_time_pct": j["result"]["on_time_pct"], "applied": "simulated"})
    return {"audit": list(audit)[-5:]}


@app.get("/api/eval")
def eval_table() -> dict:
    return evaluate.run_eval()

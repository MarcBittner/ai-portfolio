"""FastAPI service: replay, narration, pilot plan, eval and the static page.
State is in memory; incidents are regenerated from their seed."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from replay import __version__, evaluate, llm, narrate, pilot
from replay.replay import run
from replay.scenarios import SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="outage-replay-pilot-workbench", version=__version__)
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class ReplayReq(BaseModel):
    scenario: str
    seed: int = 0
    tools: list[str]
    minutes: int = 10


class PlanReq(BaseModel):
    tools: list[str]


def _replay(req: ReplayReq) -> dict:
    if req.scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {req.scenario!r}")
    return run(req.scenario, req.seed % 1000, pilot.kinds_for(req.tools))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS),
            "gateway": llm.configured()}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s.id, "title": s.title, "blurb": s.blurb, "stack": s.stack,
             "guided": s.guided} for s in SCENARIOS.values()]


@app.get("/api/profiles")
def profiles() -> dict:
    return {"tools": {k: {"name": v[0], "signals": list(v[1])} for k, v in pilot.TOOLS.items()},
            "presets": {k: {"name": v[0], "tools": v[1]} for k, v in pilot.PRESETS.items()}}


@app.post("/api/replay")
def replay(req: ReplayReq) -> dict:
    return _replay(req)


@app.post("/api/replay/narrate")
def replay_narrate(req: ReplayReq, request: Request) -> dict:
    res = _replay(req)
    tick = next((t for t in res["ticks"] if t["minutes"] == req.minutes), None)
    if tick is None or tick["verdict"] != "cause":
        raise HTTPException(409, "no cause is named at this point of the replay")
    facts, ids, det = narrate.rca_facts(tick)
    return narrate.narrate(narrate.RCA_SYSTEM, facts, ids, det, _visitor(request), must=(tick["top"]["change"],),
                           max_tokens=160)


@app.post("/api/plan")
def plan(req: PlanReq) -> dict:
    return pilot.plan(req.tools)


@app.post("/api/plan/note")
def plan_note(req: PlanReq, request: Request) -> dict:
    p = pilot.plan(req.tools)
    facts, ids, det = narrate.note_facts(p)
    gap = tuple(i["id"] for i in p["checklist"] if i["group"] == "Scope")[:1]
    return narrate.narrate(narrate.NOTE_SYSTEM, facts, ids, det, _visitor(request), must=gap)


@app.get("/api/eval")
def eval_report() -> dict:
    if not _eval:
        rep = evaluate.evaluate()
        _eval.update(rep, table=evaluate.table(rep))
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

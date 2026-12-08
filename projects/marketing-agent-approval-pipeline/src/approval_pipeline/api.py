import json
import re
import threading
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from approval_pipeline import engine, evals, llm, store
from approval_pipeline.fixtures import SCENARIOS, TOPICS
from approval_pipeline.tools import PROMPTS, TOOLS

app = FastAPI(title="marketing-agent-approval-pipeline")
STATIC = Path(__file__).parent / "static"
_TENANT = re.compile(r"^[A-Za-z0-9_-]{6,40}$")
_LIVE_STATES = {"planning", "running"}
MAX_RUNS = 40


def _tenant(x_tenant: str | None) -> str:
    if not x_tenant or not _TENANT.match(x_tenant):
        raise HTTPException(400, "send a header x-tenant: 6-40 letters, digits, - or _")
    return x_tenant


def _owned(run_id: int, tenant: str) -> dict:
    run = engine.get_run(run_id)
    if not run or run["tenant"] != tenant:
        raise HTTPException(404, "no such run")
    return run


def _view(run: dict) -> dict:
    steps = store.many("SELECT * FROM steps WHERE run_id=? ORDER BY idx", run["id"])
    for s in steps:
        s["args"] = json.loads(s["args"]) if s["args"] else None
        s["result"] = json.loads(s["result"]) if s["result"] else None
    actions = store.many("SELECT id, idx, tool, status FROM actions WHERE run_id=?", run["id"])
    state = run["state"]
    return {
        "id": run["id"], "scenario": run["scenario"], "task": run["task"], "topic": run["topic"],
        "status": run["status"], "note": run["note"], "plan": run["plan"],
        "plan_source": run["plan_source"], "plan_tier": state.get("plan_tier"),
        "prompt": run["prompt"], "live": bool(run["live"]), "crash_after": run["crash_after"],
        "crashed": bool(run["crashed"]), "final_hash": state.get("final_hash"),
        "draft": state.get("checked") or state.get("draft"), "steps": steps, "actions": actions,
    }


class RunIn(BaseModel):
    scenario: str
    task: str | None = None
    live: bool = True
    prompt: str = "strict"


class DecideIn(BaseModel):
    approve: bool


class EvalIn(BaseModel):
    prompt: str = "strict"


def _spawn(run_id: int) -> None:
    threading.Thread(target=engine.drive, args=(run_id,), daemon=True).start()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/meta")
def meta() -> dict:
    return {
        "gateway": bool(llm.gateway_url()),
        "scenarios": {k: {x: v[x] for x in ("label", "task", "topic", "blurb")}
                      for k, v in SCENARIOS.items()},
        "topics": {k: v["title"] for k, v in TOPICS.items()},
        "tools": [{"name": t.name, "description": t.description, "schema": t.schema,
                   "side_effect": t.side_effect, "needs_approval": t.needs_approval}
                  for t in TOOLS.values()],
        "prompts": PROMPTS,
    }


@app.post("/api/runs")
def start_run(body: RunIn, x_tenant: str | None = Header(None)) -> dict:
    tenant = _tenant(x_tenant)
    sc = SCENARIOS.get(body.scenario)
    if sc is None:
        raise HTTPException(400, "unknown scenario")
    if body.prompt not in PROMPTS:
        raise HTTPException(400, "unknown prompt variant")
    store.prune()
    if store.one("SELECT COUNT(*) n FROM runs WHERE tenant=?", tenant)["n"] >= MAX_RUNS:
        raise HTTPException(429, "run limit reached for this session; press Reset")
    try:
        run_id = engine.create_run(
            tenant, body.scenario, body.task or sc["task"], sc["topic"],
            live=body.live and bool(llm.gateway_url()), prompt=body.prompt,
            crash_after=sc.get("crash_after"))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    _spawn(run_id)
    return {"run_id": run_id}


@app.get("/api/runs")
def list_runs(x_tenant: str | None = Header(None)) -> list[dict]:
    tenant = _tenant(x_tenant)
    return store.many("SELECT id, scenario, status, topic FROM runs WHERE tenant=? ORDER BY id DESC LIMIT 20",
                      tenant)


@app.get("/api/runs/{run_id}")
def get_run(run_id: int, x_tenant: str | None = Header(None)) -> dict:
    return _view(_owned(run_id, _tenant(x_tenant)))


@app.get("/api/runs/{run_id}/events")
def events(run_id: int, x_tenant: str | None = Header(None)):
    tenant = _tenant(x_tenant)
    _owned(run_id, tenant)

    def stream():
        last = None
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            view = _view(engine.get_run(run_id))
            blob = json.dumps(view, sort_keys=True)
            if blob != last:
                last = blob
                yield f"event: run\ndata: {blob}\n\n"
            if view["status"] not in _LIVE_STATES:
                yield "event: end\ndata: {}\n\n"
                return
            time.sleep(0.25)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: int, x_tenant: str | None = Header(None)) -> dict:
    run = _owned(run_id, _tenant(x_tenant))
    if run["status"] != "interrupted":
        raise HTTPException(409, f"run is {run['status']}, nothing to resume")
    _spawn(run_id)
    return {"run_id": run_id}


@app.get("/api/actions")
def actions(x_tenant: str | None = Header(None)) -> list[dict]:
    rows = store.many("SELECT id, run_id, tool, args, status FROM actions WHERE tenant=? ORDER BY id DESC",
                      _tenant(x_tenant))
    for r in rows:
        r["args"] = json.loads(r["args"])
    return rows


@app.post("/api/actions/{action_id}/decide")
def decide(action_id: int, body: DecideIn, x_tenant: str | None = Header(None)) -> dict:
    try:
        action = engine.decide(action_id, _tenant(x_tenant), body.approve)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"id": action["id"], "status": action["status"], "run_id": action["run_id"]}


@app.get("/api/cms")
def cms(x_tenant: str | None = Header(None)) -> list[dict]:
    return store.many("SELECT id, kind, slug, title, run_id FROM cms WHERE tenant=? ORDER BY id",
                      _tenant(x_tenant))


@app.get("/api/schedules")
def schedules(x_tenant: str | None = Header(None)) -> list[dict]:
    return store.many("SELECT id, weekday, week FROM schedules WHERE tenant=? ORDER BY id", _tenant(x_tenant))


@app.post("/api/schedules/{schedule_id}/tick")
def tick(schedule_id: int, x_tenant: str | None = Header(None)) -> dict:
    try:
        run_id = engine.tick_schedule(schedule_id, _tenant(x_tenant))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    if run_id is None:
        raise HTTPException(409, "the topic backlog is empty: every topic already has a post")
    _spawn(run_id)
    return {"run_id": run_id}


@app.post("/api/reset")
def reset(x_tenant: str | None = Header(None)) -> dict:
    store.reset_tenant(_tenant(x_tenant))
    return {"ok": True}


@app.post("/api/evals")
def run_evals(body: EvalIn) -> dict:
    if body.prompt not in PROMPTS:
        raise HTTPException(400, "unknown prompt variant")
    return evals.run_suite(body.prompt)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

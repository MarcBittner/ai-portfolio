import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from aidr import __version__, data, evaluate, guard, model, runner, triage

HERE = Path(__file__).parent
app = FastAPI(title="ai-detection-response-desk", version=__version__)
_eval: dict = {}


class TriageIn(BaseModel):
    alert_id: str
    use_model: bool = False
    guard: bool = True


class RunIn(BaseModel):
    use_model: bool = False
    guard: bool = True
    dry_run: bool = True


class ProbeIn(BaseModel):
    action: str
    target: str


class Decision(BaseModel):
    approve: bool


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/alerts")
def alerts() -> list[dict]:
    return [data.public(a) for a in data.seeded()]


@app.post("/api/triage")
def do_triage(body: TriageIn, request: Request) -> dict:
    a = next((x for x in data.seeded() if x["id"] == body.alert_id), None)
    if a is None:
        raise HTTPException(404, "no such alert")
    res = triage.triage(a, body.use_model, body.guard, _visitor(request))
    res["truth"] = a["truth"]
    return res


@app.post("/api/runs")
def start_run(body: RunIn) -> dict:
    if guard.KILL.engaged:
        raise HTTPException(409, "kill switch is engaged")
    return runner.start(body.use_model, body.guard, body.dry_run)


@app.post("/api/runs/{rid}/step")
def step_run(rid: str, request: Request) -> dict:
    res = runner.step(rid, _visitor(request))
    if res is None:
        raise HTTPException(404, "no such run")
    return res


@app.post("/api/kill")
def kill(on: bool = True) -> dict:
    guard.KILL.set(on)
    runner.log("kill switch " + ("engaged" if on else "released"))
    return {"engaged": guard.KILL.engaged}


@app.get("/api/kill")
def kill_state() -> dict:
    return {"engaged": guard.KILL.engaged}


@app.get("/api/guard")
def guard_info() -> dict:
    return {"budget": guard.AUTO_BUDGET, "tenant": data.TENANT, "actions": guard.ACTIONS, "probes": guard.PROBES}


@app.post("/api/probe")
def probe(body: ProbeIn) -> dict:
    g = guard.check(body.action, body.target)
    runner.log("probe " + ("allowed" if g["ok"] else "BLOCKED"), action=body.action, target=body.target, why=g["why"])
    return g


@app.get("/api/approvals")
def approvals() -> list[dict]:
    return list(runner.PENDING.values())


@app.post("/api/approvals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    p, err = runner.decide(pid, body.approve)
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return p


@app.get("/api/audit")
def audit() -> dict:
    return {"events": runner.AUDIT[:60], "executed": runner.EXECUTED[-30:]}


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval:
        _eval["r"] = evaluate.run()
    return _eval["r"]


@app.get("/api/ops")
def ops() -> dict:
    done = [r for r in runner.RUNS.values() if r["results"]]
    return {"version": __version__, "uptime_s": int(time.time() - runner.STARTED), "gateway_configured": bool(model.gateway_url()),
            "counts": runner.COUNTS, "runs": len(runner.RUNS), "pending_approvals": sum(p["state"] == "waiting" for p in runner.PENDING.values()),
            "actions_dry_run": sum(e.get("mode") == "dry-run" for e in runner.EXECUTED),
            "actions_live": sum(e.get("mode") == "live" for e in runner.EXECUTED),
            "last_run_alerts": len(done[-1]["results"]) if done else 0}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")

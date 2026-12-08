import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from gwdetect import __version__, coverage, data, engine, evaluate, guard, logs, model, runner, triage

HERE = Path(__file__).parent
app = FastAPI(title="llm-gateway-detection-pipeline", version=__version__)
_eval: dict = {}


class RunIn(BaseModel):
    version: int = 2


class TriageIn(BaseModel):
    alert_id: str
    use_model: bool = False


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


@app.get("/api/overview")
def overview() -> dict:
    d = data.day()
    kinds: dict[str, int] = {}
    for e in d["events"]:
        if e["type"] != "log_heartbeat":
            kinds[e["src"]] = kinds.get(e["src"], 0) + 1
    return {"events_by_source": kinds, "day": "one synthetic day", "incidents": len(d["truth"]), "slas": triage.SLA}


@app.get("/api/alerts")
def alerts(version: int = 2) -> list[dict]:
    if version not in (1, 2):
        raise HTTPException(422, "version must be 1 or 2")
    return [{"id": a["id"], "rule": a["rule"], "name": a["name"], "severity": a["severity"], "time": logs.clock(a["t"]), "group": a["group"]}
            for a in data.alerts(version)]


@app.get("/api/rules")
def rules() -> list[dict]:
    return engine.rules()


@app.get("/api/coverage")
def cov() -> dict:
    return coverage.report()


@app.post("/api/triage")
def do_triage(body: TriageIn, request: Request) -> dict:
    a = data.find(body.alert_id)
    if a is None:
        raise HTTPException(404, "no such alert")
    c = triage.case(a, body.use_model, _visitor(request))
    c["t_clock"] = logs.clock(a["t"])
    return c


@app.post("/api/runs")
def start_run(body: RunIn) -> dict:
    if guard.KILL.engaged:
        raise HTTPException(409, "kill switch is engaged")
    if body.version not in (1, 2):
        raise HTTPException(422, "version must be 1 or 2")
    return runner.start(body.version)


@app.post("/api/runs/{rid}/step")
def step_run(rid: str) -> dict:
    res = runner.step(rid)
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
    return {"budget": guard.AUTO_BUDGET, "domain": logs.DOMAIN, "actions": guard.ACTIONS, "probes": guard.PROBES}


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
    return {"version": __version__, "uptime_s": int(time.time() - runner.STARTED), "gateway_configured": bool(model.gateway_url())}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")

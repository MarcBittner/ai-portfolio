from contextlib import suppress
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from socagent import __version__, agent, evaluate, narrate, tools, world

HERE = Path(__file__).parent
app = FastAPI(title="soc-investigation-agent", version=__version__)


class SignalIn(BaseModel):
    id: str


class SummaryIn(SignalIn):
    mode: str = "model"


class DecideIn(SignalIn):
    approve: bool


def _case(cid: str) -> dict:
    case = next((c for c in world.guided() if c["signal"]["id"] == cid), None)
    if case is None:
        raise HTTPException(404, "no such signal")
    return case


@lru_cache(maxsize=1)
def _baseline() -> dict:
    return evaluate.run(agent.Config())


def _autonomy(result: dict) -> dict:
    row = next(r for r in _baseline()["classes"] if r["class"] == result["signal"]["class"])
    action = agent.proposed_action(result)
    if result["verdict"] == "benign":
        alone = row["may_close"]
        why = f"{row['name']}: {row['false_close']} real attacks among {row['closed']} closes on labelled cases"
    elif result["verdict"] == "malicious":
        alone = row["may_act"]
        why = f"{row['name']}: {row['false_action']} false alarms among {row['acted']} actions on labelled cases"
    else:
        return {"action": action, "alone": False, "why": "The evidence does not settle it, so the case goes over with everything collected"}
    return {"action": action, "alone": alone, "why": f"{why} (needs at least {evaluate.MIN_DECIDED} with none wrong)"}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/signals")
def signals() -> list[dict]:
    return [c["signal"] | {"class_name": world.CLASSES[c["signal"]["class"]]} for c in world.guided()]


@app.post("/api/investigate")
def investigate(body: SignalIn) -> dict:
    result = agent.investigate(_case(body.id))
    auto = _autonomy(result)
    who = "agent acted alone (simulated)" if auto["alone"] else "queued for analyst"
    return result | {"autonomy": auto, "questions": agent.open_questions(result), "audit": agent.audit_chain(result, auto["action"], who)}


@app.post("/api/summary")
def summary(body: SummaryIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return narrate.summarise(agent.investigate(_case(body.id)), body.mode, visitor)


@app.post("/api/decide")
def decide(body: DecideIn) -> dict:
    result = agent.investigate(_case(body.id))
    action = agent.proposed_action(result)
    detail = f"approved: {action} (simulated)" if body.approve else f"rejected: {action}"
    return {"audit": agent.audit_chain(result, detail, "analyst decision")}


@app.post("/api/probe-tenant")
def probe(body: SignalIn) -> dict:
    case = _case(body.id)
    mine = case["signal"]["tenant"]
    other = next(t for t in world.TENANTS if t != mine)
    box = tools.Toolbox(mine, case["events"])
    with suppress(tools.TenantViolation):
        box.query("identity_events", f"Show sign-ins for {other}", tenant=other)
    return box.calls[-1]


@app.get("/api/eval")
def eval_() -> dict:
    return _baseline()


@app.get("/api/changes")
def changes() -> list[dict]:
    return [{"id": k, "label": v[0]} for k, v in evaluate.CHANGES.items()]


@app.post("/api/gate/{change}")
def gate(change: str) -> dict:
    if change not in evaluate.CHANGES:
        raise HTTPException(404, "no such change")
    return evaluate.gate(change)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")

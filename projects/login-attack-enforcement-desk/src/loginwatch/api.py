import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import bounty, gate, note, rules, traffic

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
ATTEMPTS = traffic.hour()
HITS = rules.matches(ATTEMPTS)
STATS = rules.per_rule(ATTEMPTS, HITS)

app = FastAPI(title="Login attack desk")
lock = threading.Lock()
state: dict = {}


def reset() -> None:
    state.update(modes={r: "monitor" for r in rules.RULES}, findings=bounty.seed(), sources=dict(gate.SOURCES),
                 log=[])


reset()


class Mode(BaseModel):
    mode: str


class Step(BaseModel):
    action: str
    severity: str | None = None


def snapshot() -> dict:
    modes = state["modes"]
    return {
        "totals": rules.replay(ATTEMPTS, HITS, modes),
        "rules": [dict(id=r, name=n, detail=d, mode=modes[r], **STATS[r]) for r, (n, d) in rules.RULES.items()],
        "limit": rules.MAX_PLAYERS_BLOCKED,
        "endpoints": rules.by_endpoint(ATTEMPTS),
        "log": rules.sample_log(ATTEMPTS, HITS, modes),
        "audit": state["log"],
        "findings": [bounty.view(f) for f in state["findings"]],
        "gate": {"sources": state["sources"], "missing": gate.check(state["sources"])},
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def get_state() -> dict:
    return snapshot()


@app.post("/api/reset")
def post_reset() -> dict:
    with lock:
        reset()
        return snapshot()


@app.post("/api/rules/{rule}")
def set_mode(rule: str, body: Mode) -> dict:
    if rule not in rules.RULES or body.mode not in rules.MODES:
        raise HTTPException(404, "No such rule or mode")
    with lock:
        current = state["modes"][rule]
        why = rules.refusal(rule, current, body.mode, STATS[rule])
        name = rules.RULES[rule][0]
        if why:
            state["log"].insert(0, f"Refused: {name}, {current} to {body.mode}. {why}")
            raise HTTPException(409, why)
        state["modes"][rule] = body.mode
        state["log"].insert(0, f"{name}: {current} to {body.mode}")
        return snapshot()


@app.post("/api/findings/{finding}")
def step(finding: str, body: Step) -> dict:
    with lock:
        item = next((f for f in state["findings"] if f["id"] == finding), None)
        if not item:
            raise HTTPException(404, "No such finding")
        why = bounty.act(item, body.action, body.severity)
        if why:
            raise HTTPException(409, why)
        return snapshot()


@app.post("/api/gate/fix")
def fix_routes() -> dict:
    with lock:
        state["sources"] = gate.fixed(gate.SOURCES)
        return snapshot()


@app.post("/api/note")
def incident_note(request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return note.write(rules.replay(ATTEMPTS, HITS, state["modes"]), visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

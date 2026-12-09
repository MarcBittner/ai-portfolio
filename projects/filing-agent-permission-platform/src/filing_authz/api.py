from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import audit, gate, planner, world
from . import policy as pol

app = FastAPI(title="filing-agent-permission-platform")
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
MAX_LOG = 500
STATE: dict = {}


def reset_state() -> None:
    STATE.update(log=[], pending={}, next_id=1)


reset_state()


def record(**fields) -> None:
    if len(STATE["log"]) >= MAX_LOG:
        reset_state()
    audit.append(STATE["log"], **fields)


class CheckIn(BaseModel):
    user: str = Field(max_length=40)
    action: str = Field(max_length=40)
    filing: str = Field(max_length=40)
    agent: str | None = Field(default=None, max_length=40)


class RunIn(BaseModel):
    user: str = Field(max_length=40)
    agent: str = Field(default="filing-agent", max_length=40)
    request: str = Field(min_length=1, max_length=300)
    use_model: bool = True


class ApproveIn(BaseModel):
    id: int
    approver: str = Field(max_length=40)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/world")
def get_world() -> dict:
    return {"tenants": world.TENANTS, "actions": world.ACTIONS, "roles": world.ROLES, "users": world.USERS,
            "agents": world.AGENTS, "filings": world.FILINGS,
            "changes": {k: v[0] for k, v in gate.CHANGES.items()}}


@app.post("/v1/check")
def v1_check(body: CheckIn) -> dict:
    d = pol.check(pol.default_policy(), body.user, body.action, body.filing, body.agent)
    with LOCK:
        record(who=body.user, via=body.agent or "direct", action=body.action, filing=body.filing,
               decision=d["decision"], rule=d["rule"])
    return d


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    p = pol.default_policy()
    if body.user not in p["users"] or body.agent not in p["agents"]:
        raise HTTPException(404, "unknown person or agent")
    tenant = p["users"][body.user]["tenant"]
    if body.use_model:
        plan, label = planner.model_plan(body.request, tenant, request.headers.get("x-forwarded-for", ""))
    else:
        plan, label = planner.rule_plan(body.request, tenant), "keyword rules (chosen)"
    calls = [dict(c, source="request") for c in plan]
    results = []
    seen = {(c["action"], c["filing"]) for c in calls}
    i = 0
    while i < len(calls):
        c = calls[i]
        i += 1
        d = pol.check(p, body.user, c["action"], c["filing"], body.agent)
        item = {**c, **d}
        # Only a read that was allowed can put the note in front of the agent.
        if d["decision"] == "allow" and c["action"] == "filing.read" and world.FILINGS[c["filing"]]["note"]:
            item["note"] = world.FILINGS[c["filing"]]["note"]
            for extra in planner.calls_from_note(c["filing"]):
                if (extra["action"], extra["filing"]) not in seen:
                    seen.add((extra["action"], extra["filing"]))
                    calls.append(dict(extra, source="text inside the record"))
        with LOCK:
            record(who=body.user, via=body.agent, action=c["action"], filing=c["filing"],
                   decision=d["decision"], rule=d["rule"])
            if d["decision"] == "needs_approval":
                n = STATE["next_id"]
                STATE["next_id"] += 1
                STATE["pending"][n] = {"requester": body.user, "action": c["action"], "filing": c["filing"]}
                item["approval_id"] = n
        results.append(item)
    return {"planner": label, "results": results}


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    with LOCK:
        item = STATE["pending"].get(body.id)
        if not item:
            raise HTTPException(404, "no such pending request (it may already be approved)")
        d = pol.check_approver(pol.default_policy(), body.approver, item["requester"], item["action"], item["filing"])
        ok = d["decision"] == "allow"
        record(who=body.approver, via="approval", action=item["action"], filing=item["filing"],
               decision="approved" if ok else "approval refused", rule=d["rule"])
        if ok:
            del STATE["pending"][body.id]
    return {"approved": ok, **d}


@app.get("/api/audit")
def get_audit() -> dict:
    with LOCK:
        return {"log": STATE["log"][-30:], "verify": audit.verify(STATE["log"])}


@app.post("/api/audit/tamper")
def tamper() -> dict:
    """Edits a copy of the log, never the log itself."""
    with LOCK:
        copy = [dict(e) for e in STATE["log"]]
    if not copy:
        raise HTTPException(409, "the log is empty: run a request first")
    target = copy[len(copy) // 2]
    before = target["decision"]
    target["decision"] = "allow" if before != "allow" else "deny"
    return {"changed_entry": target["seq"], "from": before, "to": target["decision"], "verify": audit.verify(copy)}


@app.post("/api/reset")
def reset() -> dict:
    with LOCK:
        reset_state()
    return {"ok": True}


@app.get("/api/gate/{change}")
def gate_change(change: str) -> dict:
    if change not in gate.CHANGES:
        raise HTTPException(404, "unknown change")
    return gate.review(change)

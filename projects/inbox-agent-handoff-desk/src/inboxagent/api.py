import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from inboxagent import evals
from inboxagent.agent import Desk
from inboxagent.planner import from_env
from inboxagent.world import EMAILS

app = FastAPI(title="inbox-agent-handoff-desk")
lock = asyncio.Lock()


class Session:
    """One shared sandbox. Corrections and house rules survive until reset."""

    def __init__(self):
        self.desk = Desk(from_env())
        self.cases: list[dict] = []


state = Session()


class Decision(BaseModel):
    approve: bool
    note: str = Field("", max_length=300)
    body: str = Field("", max_length=2000)


class Rule(BaseModel):
    phrase: str = Field(min_length=3, max_length=60)


def current_cases() -> list[dict]:
    """A person's correction replaces the original expectation for that email."""
    corrected = {c["email"] for c in state.cases}
    return [c for c in evals.BASE_CASES if c["email"] not in corrected] + state.cases


def email_for(request_id: str) -> dict:
    found = next((e for e in EMAILS if e["id"] == request_id), None)
    if not found:
        raise HTTPException(404, "no such request")
    return found


async def snapshot() -> dict:
    desk = state.desk
    requests = [{**e, **await desk.view(e["id"])} for e in EMAILS]
    return {"planner": desk.planner.name, "requests": requests, "rules": desk.house_rules, "records": {"refunds": desk.world.refunds, "visits": desk.world.visits, "sent": desk.world.outbox}}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
async def get_state():
    async with lock:
        return await snapshot()


@app.post("/api/work")
async def work():
    async with lock:
        for email in EMAILS:
            if email["id"] not in state.desk.threads:
                await state.desk.work(email)
        return await snapshot()


@app.post("/api/requests/{request_id}/decision")
async def decision(request_id: str, body: Decision):
    async with lock:
        email = email_for(request_id)
        view = await state.desk.view(request_id)
        if not view["pending"]:
            raise HTTPException(409, "nothing is waiting for approval on this request")
        await state.desk.decide(request_id, body.approve, body.note, body.body)
        if not body.approve:
            case_id = f"correction on {request_id}: a person handles it"
            if all(c["id"] != case_id for c in state.cases):
                state.cases.append({"id": case_id, "email": email["id"], "handoff": True})
        return await snapshot()


@app.post("/api/rules")
async def add_rule(rule: Rule):
    async with lock:
        if len(state.desk.house_rules) >= 10:
            raise HTTPException(409, "ten rules is the limit; reset to start over")
        phrase = rule.phrase.strip()
        if phrase and phrase not in state.desk.house_rules:
            state.desk.house_rules.append(phrase)
        return await snapshot()


@app.post("/api/evals")
async def run_evals():
    async with lock:
        cases, rules = current_cases(), state.desk.house_rules
        planner = state.desk.planner
        return {"guarded": await evals.run_all(cases, planner, True, rules),
                "unguarded": await evals.run_all(cases, planner, False, rules)}


@app.post("/api/reset")
async def reset():
    global state
    async with lock:
        state = Session()
        return await snapshot()

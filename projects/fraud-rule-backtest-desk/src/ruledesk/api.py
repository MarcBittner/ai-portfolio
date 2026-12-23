from __future__ import annotations

import os
import sqlite3
import threading
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .data import build
from .investigate import day, investigate, narrative
from .rules import SCENARIOS, Rule, backtest

app = FastAPI(title="Fraud rule backtest desk")
lock = threading.Lock()
MAX_CASES = 200


class State:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        build(self.db)
        self.cases: dict[str, dict] = {}
        self.published: list[dict] = []


state = State()


class BacktestIn(BaseModel):
    scenario: Literal["structuring", "mule", "takeover", "card testing"]
    rule: Rule


class CaseIn(BaseModel):
    account_id: str = Field(max_length=20)
    rule_name: str = Field(max_length=80)


class DecisionIn(BaseModel):
    decision: Literal["escalate", "close"]
    note: str = Field(default="", max_length=500)


@app.get("/health")
def health() -> dict:
    with lock:
        return {"ok": True, "transactions": state.db.execute("SELECT COUNT(*) FROM txns").fetchone()[0]}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    with lock:
        return [{**s, "live_result": backtest(state.db, s["live"], s["id"])["summary"]} for s in SCENARIOS]


@app.post("/api/backtest")
def run_backtest(body: BacktestIn) -> dict:
    with lock:
        result = backtest(state.db, body.rule, body.scenario)
    for a in result["alerts"]:
        a["when"] = day(a["first_hit"])
    return result


@app.get("/api/rules")
def published() -> list[dict]:
    return state.published


@app.post("/api/rules")
def publish(body: BacktestIn) -> list[dict]:
    with lock:
        summary = backtest(state.db, body.rule, body.scenario)["summary"]
        if not summary["caught"]:
            raise HTTPException(409, "This rule catches none of the planted accounts, so it cannot be published.")
        state.published = (state.published + [{"version": len(state.published) + 1, "scenario": body.scenario,
                                              "rule": body.rule.model_dump(), "summary": summary,
                                              "mode": "shadow"}])[-20:]
    return state.published


@app.post("/api/cases")
def open_case(body: CaseIn) -> dict:
    with lock:
        if body.account_id in state.cases:
            return state.cases[body.account_id]
        if len(state.cases) >= MAX_CASES:
            raise HTTPException(409, "Too many open cases. Press Reset.")
        try:
            report = investigate(state.db, body.account_id)
        except KeyError:
            raise HTTPException(404, "No such account") from None
        case = {**report, "rule_name": body.rule_name, "status": "open", "note": "", "filing": None}
        state.cases[body.account_id] = case
        return case


@app.post("/api/cases/{account_id}/decision")
def decide(account_id: str, body: DecisionIn) -> dict:
    with lock:
        case = state.cases.get(account_id)
        if not case:
            raise HTTPException(404, "No such case")
        if body.decision != case["recommendation"] and len(body.note.strip()) < 10:
            raise HTTPException(422, "You are overruling the checks: write a note of at least 10 characters.")
        if body.decision == "escalate" and not any(c["flagged"] for c in case["checks"]):
            raise HTTPException(422, "No check cites any transaction, so there is nothing to draft a filing from.")
        case["status"] = "escalated" if body.decision == "escalate" else "closed"
        case["note"] = body.note.strip()
        case["filing"] = narrative(case) if body.decision == "escalate" else None
        return case


@app.post("/api/reset")
def reset() -> dict:
    global state
    with lock:
        state = State()
    return {"ok": True}


dist = os.environ.get("WEB_DIST", "web/dist")
if os.path.isdir(dist):
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")

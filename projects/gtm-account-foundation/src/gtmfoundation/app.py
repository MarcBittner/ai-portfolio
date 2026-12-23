from datetime import date
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import access, ask
from .warehouse import Warehouse

app = FastAPI(title="GTM account foundation")
lock = Lock()


class State:
    def __init__(self) -> None:
        self.warehouse = Warehouse()
        self.ledger = access.Ledger()
        self.changes = access.Changes(self.ledger)


state = State()


class Match(BaseModel):
    record_id: str
    crm_id: str


class Load(BaseModel):
    kind: Literal["good", "broken"]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)


class Request(BaseModel):
    who: str
    what: str = Field(min_length=5, max_length=200)


class Approval(BaseModel):
    who: str


Role = Literal["marketing_analyst", "sales_ops", "finance", "data_engineer"]


def plain(rows: list[dict]) -> list[dict]:
    return [{k: v.isoformat() if isinstance(v, date) else v for k, v in r.items()} for r in rows]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/reset")
def reset() -> dict:
    global state
    with lock:
        state = State()
    return {"ok": True}


@app.get("/api/foundation")
def foundation(role: Role = "sales_ops") -> dict:
    with lock:
        w = state.warehouse
        return {
            "accounts": access.mask(role, plain(w.rows("SELECT * FROM account_360 ORDER BY arr DESC, account"))),
            "queue": w.rows("SELECT record_id, source, company, website FROM vendor_match "
                            "WHERE crm_id IS NULL ORDER BY record_id"),
            "matched": w.rows("SELECT matched_by, count(*) AS records FROM vendor_match GROUP BY 1 ORDER BY 2 DESC"),
            "crm": w.rows("SELECT crm_id, name FROM crm_accounts ORDER BY name"),
            "checks": w.checks(),
            "loads": w.loads,
        }


@app.post("/api/match")
def match(body: Match) -> dict:
    with lock:
        w = state.warehouse
        waiting = w.rows("SELECT record_id FROM vendor_match WHERE record_id = ? AND crm_id IS NULL", [body.record_id])
        known = w.rows("SELECT crm_id FROM crm_accounts WHERE crm_id = ?", [body.crm_id])
        if not waiting or not known:
            raise HTTPException(409, "That record is not waiting, or the account does not exist.")
        w.db.execute("INSERT INTO steward_decisions VALUES (?, ?, 'Ana')", [body.record_id, body.crm_id])
        state.ledger.add("Ana", f"matched vendor record {body.record_id} to account {body.crm_id}")
    return {"ok": True}


@app.post("/api/load")
def load(body: Load) -> dict:
    with lock:
        result = state.warehouse.load_intent(body.kind)
        state.ledger.add("pipeline", f"{result['status']} {result['file']}")
    return result


@app.post("/api/ask")
def question(body: Question) -> dict:
    with lock:
        return ask.answer(state.warehouse, body.question)


@app.post("/api/answer-test")
def answer_test() -> dict:
    with lock:
        return ask.run_tests(state.warehouse)


@app.get("/api/access")
def access_view(role: Role = "marketing_analyst") -> dict:
    with lock:
        allowed = access.POLICY["roles"][role]["tables"]
        sample = {}
        for table, order in (("contacts", "contact_id"), ("subscriptions", "billing_id")):
            if table in allowed:
                rows = state.warehouse.rows(f"SELECT * FROM {table} ORDER BY {order} LIMIT 5")
                sample[table] = access.mask(role, plain(rows))
            else:
                sample[table] = None
        return {"sample": sample, "policy": access.POLICY, "changes": state.changes.items,
                "audit": state.ledger.entries[::-1], "broken_at": state.ledger.broken_at()}


@app.post("/api/changes")
def request_change(body: Request) -> dict:
    with lock:
        try:
            return state.changes.request(body.who, body.what)
        except access.Denied as why:
            raise HTTPException(403, str(why)) from why


@app.post("/api/changes/{change_id}/approve")
def approve(change_id: int, body: Approval) -> dict:
    with lock:
        try:
            return state.changes.approve(change_id, body.who)
        except access.Denied as why:
            raise HTTPException(403, str(why)) from why

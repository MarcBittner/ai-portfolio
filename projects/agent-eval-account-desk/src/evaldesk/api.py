import sqlite3
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import core, evals
from .data import TODAY, seed

app = FastAPI(title="Agent eval account desk")
lock = threading.Lock()
state: dict[str, sqlite3.Connection] = {}


def fresh() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    seed(db)
    return db


state["db"] = fresh()


def account(account_id: str):
    row = state["db"].execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such account")
    return row


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/portfolio")
def portfolio():
    with lock:
        return {"today": TODAY, "accounts": core.portfolio(state["db"])}


@app.get("/api/accounts/{account_id}")
def detail(account_id: str):
    with lock:
        db, a = state["db"], account(account_id)
        weeks = db.execute("SELECT week, traces, evaluated FROM usage WHERE account_id = ? ORDER BY week", (a["id"],))
        teams = db.execute("SELECT name, onboarded, eval_runs_30d FROM teams WHERE account_id = ?", (a["id"],))
        return {**core.summary(db, a), "champion": a["champion"], "agent": a["agent"], "goal": a["goal"],
                "signals": core.signals(db, a), "weeks": [dict(r) for r in weeks], "teams": [dict(r) for r in teams],
                "check": {"label": evals.CHECKS[a["check_key"]][0], "source": evals.source(a["check_key"])}}


@app.post("/api/accounts/{account_id}/evaluate")
def evaluate(account_id: str):
    with lock:
        return core.run_eval(state["db"], account(account_id), "v1")


@app.post("/api/accounts/{account_id}/compare")
def compare(account_id: str):
    with lock:
        return core.compare(state["db"], account(account_id))


@app.get("/api/accounts/{account_id}/qbr")
def qbr(account_id: str):
    with lock:
        return core.qbr(state["db"], account(account_id))


@app.post("/api/reset")
def reset():
    with lock:
        state["db"] = fresh()
        return {"ok": True}

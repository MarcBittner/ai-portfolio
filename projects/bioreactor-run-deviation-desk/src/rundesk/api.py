from __future__ import annotations

import threading
from collections import OrderedDict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rundesk import agent, evaluate, history

app = FastAPI(title="Bioreactor run deviation desk")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200

_records: OrderedDict[str, dict[str, dict]] = OrderedDict()
_lock = threading.Lock()


class AlertRef(BaseModel):
    alert: str = Field(max_length=64)


class Approval(AlertRef):
    approver: str = Field(min_length=1, max_length=60)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)


def _alert(alert_id: str) -> dict:
    a = history.alert(alert_id)
    if a is None:
        raise HTTPException(404, "no such alert")
    return a


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "runs": len(history.runs())}


@app.get("/api/runs")
def list_runs() -> list[dict]:
    return [{"id": r["id"], "alerts": r["alerts"], "quarantined": len(r["quarantined"])} for r in history.runs().values() if r["live"]]


@app.get("/api/runs/{run_id}")
def one_run(run_id: str) -> dict:
    r = history.runs().get(run_id)
    if r is None:
        raise HTTPException(404, "no such run")
    return {"id": run_id, "points": r["points"], "alerts": r["alerts"], "quarantined": r["quarantined"],
            "raw_sample": {"controller": r["raw"].controller[:2], "lab": r["raw"].lab[:2]}}


@app.post("/api/explain")
def explain(body: AlertRef, x_session: str = Header("anon", max_length=64)) -> dict:
    return agent.explain(_alert(body.alert), x_session)


@app.post("/api/ask")
def ask(body: Question, x_session: str = Header("anon", max_length=64)) -> dict:
    return agent.ask_history(body.question, x_session)


@app.post("/api/records")
def open_record(body: Approval, x_session: str = Header("anon", max_length=64)) -> dict:
    a = _alert(body.alert)
    approver = body.approver.strip()
    if not approver:
        raise HTTPException(422, "a named person must approve")
    with _lock:
        mine = _records.setdefault(x_session, {})
        _records.move_to_end(x_session)
        while len(_records) > MAX_SESSIONS:
            _records.popitem(last=False)
        if a["id"] in mine:
            raise HTTPException(409, "a record for this alert is already open")
        mine[a["id"]] = {
            "number": f"DEV-{len(mine) + 1:03d}", "alert": a["id"], "approved_by": approver,
            "opened": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "summary": agent.template(a), "source_rows": [e["row"] for e in a["evidence"]],
        }
        return mine[a["id"]]


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_table() -> dict:
    return _eval()

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import day, evaluate, llm, mapping, pipeline, plan

app = FastAPI(title="Payment and scheduling replay desk")
STATIC = Path(__file__).parent / "static"


class Mapping(BaseModel):
    path: str = Field(max_length=60)
    multiply: int


class Replay(Mapping):
    approver: str = Field(min_length=2, max_length=40)


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/day")
def run_day():
    events = day.events()
    n, h = pipeline.naive(events), pipeline.hardened(events)
    return {"events": len(events), "naive": pipeline.scorecard(n, events), "hardened": pipeline.scorecard(h, events),
            "naive_rows": pipeline.reconcile(n), "hardened_rows": pipeline.reconcile(h),
            "log": h.log, "dead": [{"event_id": e.event_id, "appt": e.appt, "why": w, "payload": e.payload} for e, w in h.dead]}


@app.post("/api/propose")
def propose(request: Request):
    return mapping.propose(request.client.host if request.client else "")


@app.post("/api/check")
def check(m: Mapping):
    verdict = mapping.check(m.model_dump())
    return {"check": verdict, "plan": plan.build(m.model_dump()) if verdict["accepted"] else None}


@app.post("/api/replay")
def replay(r: Replay):
    m = {"path": r.path, "multiply": r.multiply}
    verdict = mapping.check(m)
    if not verdict["accepted"]:
        raise HTTPException(409, "replay refused: " + verdict["reason"])
    events = day.events()
    s = pipeline.hardened(events)
    changed = pipeline.replay(s, m)
    balances = dict(s.balance)
    for e in events:
        pipeline.consume(s, e, m, now=24 * 3600)
    appts = day.appointments()
    return {"approver": r.approver, "changed": changed, "second_replay_changed": sum(balances[a] != s.balance[a] for a in balances),
            "after": pipeline.scorecard(s, events), "rows": pipeline.reconcile(s),
            "needs_person": [{"appt": a, "patient": appts[a]["patient"], "office": appts[a]["office"],
                              "cents": s.balance[a], "why": "charged after the visit was cancelled: books match the processor, "
                              "but the front desk has to decide on a refund"} for a in dict.fromkeys(s.flags)]}


@app.get("/api/eval")
def run_eval():
    return evaluate.run()

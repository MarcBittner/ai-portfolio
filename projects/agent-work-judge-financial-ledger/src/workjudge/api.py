from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import harness, judge, ledger

app = FastAPI(title="Agent work judge")
STATIC = Path(__file__).parent / "static"
LEDGER = ledger.Ledger()
BATCHES = {
    1: ledger.make_entries("acme", 30, 21, ledger.PERIODS[:2]) + ledger.make_entries("birch", 20, 22, ledger.PERIODS[:2]),
    2: ledger.make_entries("acme", 20, 23, ledger.PERIODS[1:3], start_id=30) + ledger.make_entries("birch", 10, 24, ledger.PERIODS[2:3], start_id=20),
}


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=judge.MAX_CODE + 1)


class IngestIn(BaseModel):
    batch: int | None = None
    entries: list[dict] | None = None


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/harness")
def get_harness():
    return {"agents_md": harness.AGENTS_MD, "policy": harness.POLICY, "scenarios": [{"id": s["id"], "title": s["title"], "task": s["task"]} for s in harness.SCENARIOS], "reference_solution": harness.CLEAN}


@app.post("/api/run/{scenario}")
def run(scenario: str):
    try:
        return harness.run_scenario(scenario)
    except KeyError:
        raise HTTPException(404, "unknown scenario") from None


@app.post("/api/judge")
def judge_code(body: CodeIn):
    return judge.judge(body.code)


@app.post("/api/ledger/reset")
def reset():
    LEDGER.reset()
    return {"ok": True}


@app.post("/api/ledger/ingest")
def ingest(body: IngestIn):
    if body.batch is not None:
        if body.batch not in BATCHES:
            raise HTTPException(422, "batch is 1 or 2")
        entries = BATCHES[body.batch]
    else:
        entries = body.entries or []
    if len(entries) > 500:
        raise HTTPException(422, "at most 500 entries per call")
    for e in entries:
        if not isinstance(e, dict) or not {"id", "tenant", "period", "account", "amount"} <= e.keys():
            raise HTTPException(422, "each entry needs id, tenant, period, account, amount")
    return LEDGER.ingest(entries)


@app.get("/api/ledger/pnl")
def pnl(tenant: str = Query(max_length=40)):
    return LEDGER.pnl(tenant)


@app.get("/api/ledger/reconcile")
def reconcile():
    return LEDGER.reconcile()

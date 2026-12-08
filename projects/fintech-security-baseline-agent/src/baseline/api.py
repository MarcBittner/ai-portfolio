from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from baseline import __version__, agent, assistant, estate, evaluate, narrate
from baseline.agent import Run
from baseline.controls import CONTROLS, NOT_ASSESSED
from baseline.guard import Blocked

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="fintech-security-baseline-agent", version=__version__)


class Probe(BaseModel):
    tool: str = Field(max_length=40)
    account: str = Field(max_length=40)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = False


class Start(BaseModel):
    budget: int = Field(40, ge=1, le=60)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0]


@lru_cache(maxsize=1)
def _baseline() -> dict:
    return Run().execute().result()


def _run(run_id: str) -> Run:
    if run_id not in agent.RUNS:
        raise HTTPException(404, "unknown run")
    return agent.RUNS[run_id]


def _result(run_id: str | None) -> dict:
    if run_id:
        return _run(run_id).result()
    return _baseline()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "checks": len(evaluate.TRUTH)}


@app.get("/api/estate")
def get_estate() -> dict:
    return {"accounts": estate.ACCOUNTS, "in_scope": sorted(Run().guard.scope), "inventory": estate.inventory()}


@app.post("/api/runs")
def start_run(body: Start | None = None) -> dict:
    run = agent.start(budget=body.budget if body else 40)
    return {"id": run.id}


@app.get("/api/runs/{run_id}")
def poll(run_id: str, since: int = 0) -> dict:
    return _run(run_id).snapshot(since)


@app.post("/api/runs/{run_id}/kill")
def kill(run_id: str) -> dict:
    run = _run(run_id)
    run.guard.kill.set()
    return {"id": run.id, "kill": True}


@app.get("/api/runs/{run_id}/result")
def run_result(run_id: str) -> dict:
    return _run(run_id).result()


@app.post("/api/probe")
def probe(p: Probe) -> dict:
    r = Run()
    try:
        r.tool(p.tool, p.account)
    except Blocked as e:
        return {"allowed": False, "code": e.code, "reason": e.reason, "audit": r.guard.audit}
    return {"allowed": True, "audit": r.guard.audit}


@app.get("/api/findings/{fid}")
def finding(fid: str, request: Request, run: str | None = None, explain: bool = False) -> dict:
    found = next((f for f in _result(run)["findings"] if f["id"] == fid), None)
    if not found:
        raise HTTPException(404, "unknown finding")
    out = dict(found)
    if explain:
        out["explanation"] = narrate.explain(found, _visitor(request))
    return out


@app.get("/api/controls")
def controls(run: str | None = None) -> dict:
    res = _result(run)
    rows = []
    for cid, (stmt, q) in CONTROLS.items():
        fs = [f["id"] for f in res["findings"] if f["control"] == cid]
        rows.append({"id": cid, "statement": stmt, "bank_question": q, "findings": fs,
                     "status": "not assessed" if cid in NOT_ASSESSED else "failing" if fs else "passing",
                     "note": NOT_ASSESSED.get(cid, "")})
    return {"controls": rows}


@app.post("/api/ask")
def ask(body: Ask, request: Request, run: str | None = None) -> dict:
    return assistant.answer(body.question, _result(run), body.use_model, _visitor(request))


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

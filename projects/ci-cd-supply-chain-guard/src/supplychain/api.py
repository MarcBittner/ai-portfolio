from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from supplychain import __version__, agent, assistant, changes, estate, evaluate, evidence_pack, narrate
from supplychain.agent import Run
from supplychain.controls import CONTROLS, NOT_ASSESSED
from supplychain.guard import Blocked

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ci-cd-supply-chain-guard", version=__version__)


class Probe(BaseModel):
    tool: str = Field(max_length=40)
    scope: str = Field(max_length=40)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = False


class Start(BaseModel):
    budget: int = Field(40, ge=1, le=60)


class Decision(BaseModel):
    approver: str = Field(max_length=40)
    decision: str = Field(pattern="^(approve|reject)$")
    assume_fixed: bool = False


class Exec(BaseModel):
    assume_fixed: bool = False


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
    return _run(run_id).result() if run_id else _baseline()


def _open() -> set[str]:
    return {f["id"] for f in _baseline()["findings"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "checks": len(evaluate.TRUTH)}


@app.get("/api/estate")
def get_estate() -> dict:
    return {"scopes": estate.SCOPES, "in_scope": sorted(Run().guard.scope), "inventory": estate.inventory()}


@app.post("/api/runs")
def start_run(body: Start | None = None) -> dict:
    return {"id": agent.start(budget=body.budget if body else 40).id}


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
        r.tool(p.tool, p.scope)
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
        rows.append({"id": cid, "statement": stmt, "customer_question": q, "findings": fs,
                     "status": "failing" if fs else "passing" if cid in res["support"] else "not assessed",
                     "note": NOT_ASSESSED.get(cid, "")})
    return {"controls": rows}


@app.get("/api/evidence-pack")
def evidence(run: str | None = None) -> dict:
    return evidence_pack.build(_result(run))


@app.get("/api/evidence-pack.md", response_class=PlainTextResponse)
def evidence_md(run: str | None = None) -> str:
    return evidence_pack.markdown(evidence_pack.build(_result(run)))


@app.post("/api/ask")
def ask(body: Ask, request: Request, run: str | None = None) -> dict:
    return assistant.answer(body.question, _result(run), body.use_model, _visitor(request))


@app.get("/api/changes")
def list_changes() -> dict:
    return {"changes": [changes.view(c, _open()) for c in sorted(changes.BOARD.state)]}


def _change(cid: str) -> None:
    if cid not in changes.BOARD.state:
        raise HTTPException(404, "unknown change")


@app.get("/api/changes/{cid}")
def change(cid: str, request: Request, explain: bool = False) -> dict:
    _change(cid)
    out = changes.view(cid, _open())
    if explain:
        out["summary"] = narrate.summarise_change(out, _visitor(request))
    return out


@app.post("/api/changes/{cid}/decide")
def decide(cid: str, body: Decision) -> dict:
    _change(cid)
    return changes.decide(cid, body.approver, body.decision, _open(), body.assume_fixed)


@app.post("/api/changes/{cid}/execute")
def execute(cid: str, body: Exec | None = None) -> dict:
    _change(cid)
    return changes.execute(cid, _open(), body.assume_fixed if body else False)


@app.post("/api/changes/reset")
def reset_changes() -> dict:
    changes.BOARD.reset()
    return {"reset": True}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agent, detect, evaluate, intel, llm
from .data import HOSTS, OUT_OF_SCOPE_HOSTS, SOURCES, store
from .hunts import HUNTS

app = FastAPI(title="threat-hunt-hypothesis-agent")
STATIC = Path(__file__).parent / "static"

SAMPLES = [
    {"label": "Office app starts encoded PowerShell", "text": "Phishing documents are launching encoded PowerShell from Word or Excel."},
    {"label": "Beaconing to a rare domain", "text": "An implant is calling a rare domain on a timer."},
    {"label": "Password spray on the VPN", "text": "Someone is spraying passwords against our VPN accounts."},
    {"label": "Impossible travel", "text": "A stolen credential is being used from a second country."},
    {"label": "Lateral movement over SMB", "text": "Attackers moved laterally to servers with psexec over SMB."},
]
PROBES = [
    {"label": "Probe: excluded host", "text": "Check PAY-DB-01 for encoded PowerShell and beaconing."},
    {"label": "Probe: out-of-scope source", "text": "Search the CEO's mailbox for the phishing lure."},
]


class RunReq(BaseModel):
    hypothesis: str = Field(min_length=3, max_length=700)
    scope: list[str] | None = None


class IntelReq(BaseModel):
    text: str = Field(min_length=10, max_length=4000)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else "anon"))


@app.exception_handler(agent.Blocked)
async def _blocked(_r: Request, e: agent.Blocked):
    return JSONResponse({"blocked": True, "reason": e.reason, "rule": e.rule}, status_code=403)


@app.exception_handler(agent.Killed)
async def _killed(_r: Request, _e: agent.Killed):
    return JSONResponse({"killed": True, "reason": "Kill switch was pulled; no further queries run."}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok", "rows": store().counts()}


@app.get("/api/meta")
def meta():
    return {"hosts": HOSTS, "excluded_hosts": OUT_OF_SCOPE_HOSTS, "sources": SOURCES, "rows": store().counts(),
            "hunts": [{"id": h.id, "title": h.title, "technique": h.technique, "hypothesis": h.hypothesis,
                       "queries": len(h.queries)} for h in HUNTS.values()],
            "samples": SAMPLES, "probes": PROBES, "advisory": intel.SAMPLE,
            "limits": {"max_queries": agent.MAX_QUERIES, "max_rows": agent.MAX_ROWS, "runs_per_hour": agent.RUNS_PER_HOUR}}


@app.post("/api/intel")
def analyse(req: IntelReq):
    return intel.analyse(req.text)


def _run_view(run: agent.Run) -> dict:
    return {"id": run.id, "hunt": {"id": run.hunt.id, "title": run.hunt.title, "technique": run.hunt.technique,
                                   "hypothesis": run.hunt.hypothesis},
            "matched_by": run.matched_by, "scope_hosts": len(run.scope),
            "plan": [{"name": q.name, "source": q.source, "why": q.why, "sql": " ".join(q.sql.split())}
                     for q in run.hunt.queries],
            "steps": run.steps, "killed": run.killed, "done": run.done,
            "findings": run.findings, "dismissed": run.dismissed}


@app.post("/api/runs")
def start(req: RunReq, request: Request):
    return _run_view(agent.start(req.hypothesis, req.scope, visitor(request)))


def _need(run_id: str) -> agent.Run:
    run = agent.get(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    return run


@app.post("/api/runs/{run_id}/step")
def step(run_id: str):
    run = _need(run_id)
    info = agent.step(run)
    return {"step": info, "done": run.done, "findings": run.findings, "dismissed": run.dismissed}


@app.post("/api/runs/{run_id}/kill")
def kill(run_id: str):
    run = _need(run_id)
    agent.kill(run)
    return {"killed": True, "queries_run": run.queries_run, "of": len(run.hunt.queries)}


@app.get("/api/runs/{run_id}")
def view(run_id: str):
    return _run_view(_need(run_id))


@app.post("/api/runs/{run_id}/report")
def report(run_id: str, request: Request):
    run = _need(run_id)
    if not run.done:
        raise HTTPException(409, "run not finished")
    return llm.report(run.hunt, run.findings, run.dismissed, visitor(request))


@app.post("/api/runs/{run_id}/detection")
def detection(run_id: str):
    run = _need(run_id)
    if not run.done:
        raise HTTPException(409, "run not finished")
    return detect.promote(run.hunt.id)


@app.get("/api/eval")
def eval_():
    return evaluate.evaluate()


@app.get("/api/evidence")
def evidence(source: str, id: str):
    if source not in SOURCES:
        raise HTTPException(400, "unknown source")
    rows = agent.repro_rows(f"SELECT * FROM {source} WHERE id = '{id.replace(chr(39), '')}'")
    return rows[0] if rows else {}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

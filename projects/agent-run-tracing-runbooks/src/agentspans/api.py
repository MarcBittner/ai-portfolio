import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import analyze, diagnosis_llm, evaluate, fleet, gateway, runbooks

app = FastAPI(title="agent-run-tracing-runbooks")
AUDIT: deque = deque(maxlen=100)
PAGE = Path(__file__).parent / "static" / "index.html"


def _window(sid: str) -> dict:
    try:
        return fleet.window(sid)
    except KeyError:
        raise HTTPException(404, "unknown scenario") from None


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True, "model_configured": gateway.configured()}


@app.get("/api/scenarios")
def scenarios():
    return [{"id": s.id, "title": s.title, "story": s.story} for s in fleet.SCENARIOS]


@app.get("/api/window/{sid}")
def window(sid: str):
    traces = _window(sid)
    items = [(s, 1.0) for s in traces.values()]
    return {"runs": len(traces), "spans": sum(len(s) for s in traces.values()),
            "agents": analyze.split(items), "tools": analyze.tool_rollup(traces), "alerts": analyze.alerts_for(items)}


@app.post("/api/investigate/{sid}")
def investigate(sid: str, request: Request, model: bool = True):
    d = analyze.diagnose(_window(sid))
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0]
    if d["cause"] == "no_fault":
        answer = {"used": False, "note": "No alert, so the model is not asked."}
    elif not model:
        answer = {"used": False, "note": "Model switched off. The rules' diagnosis is shown."}
    else:
        answer = diagnosis_llm.ask(d, visitor)
    plan = runbooks.plan(d["cause"], answer.get("cause") if answer["used"] else None)
    if plan["status"] == "ran_automatically":
        _log(sid, plan["runbook"]["id"], "ran automatically", "alert")
    return {**d, "model": answer, "plan": plan, "prompt": diagnosis_llm.prompt_for(d) if d["evidence"] else ""}


class Decision(BaseModel):
    decision: str = Field(pattern="^(approve|reject|undo)$")
    name: str = Field(min_length=1, max_length=60)


def _log(sid: str, runbook: str, what: str, who: str):
    AUDIT.appendleft({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "scenario": sid, "runbook": runbook, "what": what, "who": who})


@app.post("/api/runbook/{sid}/decide")
def decide(sid: str, body: Decision):
    d = analyze.diagnose(_window(sid))
    book = runbooks.RUNBOOKS.get(d["cause"])
    if not book:
        raise HTTPException(409, "there is no runbook to decide on")
    what = {"approve": "approved (simulated run)", "reject": "rejected", "undo": f"undone: {book['undo']}"}[body.decision]
    _log(sid, book["id"], what, body.name.strip())
    return {"audit": list(AUDIT)[:8]}


@app.get("/api/audit")
def audit():
    return list(AUDIT)[:8]


@app.get("/api/trace/{sid}/{trace_id}")
def trace_view(sid: str, trace_id: str):
    spans = _window(sid).get(trace_id)
    if not spans:
        raise HTTPException(404, "unknown trace")
    t0 = spans[0]["start_ns"]
    return {"trace_id": trace_id, "spans": [{**{k: s[k] for k in ("span_id", "parent_id", "name", "ms", "error", "attrs")},
                                             "offset_ms": (s["start_ns"] - t0) / 1_000_000} for s in spans]}


@app.get("/api/sampling/{sid}")
def sampling(sid: str, rate: float = 5, keep_errors: bool = True, keep_slow: bool = True, keep_costly: bool = True):
    if not 0 <= rate <= 100:
        raise HTTPException(422, "rate is a percentage from 0 to 100")
    return analyze.sampling_report(_window(sid), rate / 100, keep_errors, keep_slow, keep_costly)


@app.get("/api/eval")
def eval_report():
    return evaluate.report()

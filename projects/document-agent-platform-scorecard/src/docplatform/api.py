import time
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import note
from .evaluate import evaluate
from .pipeline import SCENARIOS, simulate
from .scorecard import after_fix, diagnose, slo_table, summary

app = FastAPI(title="Document agent platform scorecard")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []


@lru_cache(maxsize=16)
def hour_for(scenario: str):
    if scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return simulate(scenario)


def view(hour) -> dict:
    return {"summary": summary(hour), "slos": slo_table(hour), "minutes": hour.minutes}


def sample_runs(hour) -> list[dict]:
    picks = [max(hour.runs, key=lambda r: r.cost), max(hour.runs, key=lambda r: r.wait_s)]
    picks += [r for r in hour.runs if r.delivery > 1 and r.written][:2]
    picks += [r for r in hour.runs if r.status != "ok"][:1] + hour.runs[:3]
    seen, out = set(), []
    for r in picks:
        if r.id not in seen:
            seen.add(r.id)
            out.append({"id": r.id, "doc": r.doc, "kind": r.kind, "minute": r.finished, "release": r.release,
                        "delivery": r.delivery, "seconds": round(r.wait_s + r.work_s), "cost": round(r.cost, 4),
                        "status": r.status})
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/scenarios")
def scenarios():
    return [{"id": k, "title": t, "story": s} for k, (t, s) in SCENARIOS.items()]


@app.get("/api/hour/{scenario}")
def hour(scenario: str):
    h = hour_for(scenario)
    return view(h) | {"runs": sample_runs(h)}


@app.get("/api/hour/{scenario}/runs/{run_id}")
def run(scenario: str, run_id: str):
    r = next((r for r in hour_for(scenario).runs if r.id == run_id), None)
    if not r:
        raise HTTPException(404, "unknown run")
    return {"run": r.id, "doc": r.doc, "spans": [asdict(s) for s in r.spans()]}


class Ask(BaseModel):
    use_model: bool = False


@app.post("/api/diagnose/{scenario}")
def run_diagnosis(scenario: str, ask: Ask, request: Request):
    d = diagnose(hour_for(scenario))
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return d | {"note": note.write(d, ask.use_model, visitor)}


class Approval(BaseModel):
    approver: str = Field(default="", max_length=60)


@app.post("/api/apply/{scenario}")
def apply(scenario: str, approval: Approval):
    hour_for(scenario)
    try:
        before, after, d = after_fix(scenario)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    name = approval.approver.strip()
    entry = {"at": time.strftime("%H:%M:%SZ", time.gmtime()), "scenario": scenario, "change": d["fix"]["label"],
             "approver": name or None, "result": "applied (simulated)" if name else "refused: no approver"}
    AUDIT.append(entry)
    del AUDIT[:-50]
    if not name:
        raise HTTPException(403, "A named approver is required. The refusal was logged.")
    return {"before": view(before), "after": view(after), "change": d["fix"]["label"],
            "applied_at_minute": d["alert_minute"] + 5, "audit": AUDIT[-5:]}


@lru_cache(maxsize=1)
def cached_eval():
    return evaluate()


@app.get("/api/eval")
def eval_table():
    return cached_eval()


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    lines = ["# TYPE slo_burn_rate gauge", "# TYPE cost_per_document_usd gauge"]
    for name in SCENARIOS:
        h = hour_for(name)
        lines += [f'slo_burn_rate{{scenario="{name}",slo="{s["id"]}"}} {s["burn"]}' for s in slo_table(h)]
        lines.append(f'cost_per_document_usd{{scenario="{name}"}} {summary(h)["cost_per_document"]}')
    return "\n".join(lines) + "\n"

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import attribute, evaluate, llm, sim, slo
from .investigate import investigate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Verification carrier trace pager")


class Case(BaseModel):
    scenario: str


class Act(Case):
    action: str


def case(key: str) -> tuple[sim.Scenario, list[dict], dict, dict]:
    sc = sim.SCENARIOS.get(key)
    if not sc:
        raise HTTPException(404, "no such scenario")
    traces = sim.sample(sc)
    return sc, traces, slo.evaluate(sc), attribute.attribute(traces)


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{"key": s.key, "title": s.title, "blurb": s.blurb} for s in sim.SCENARIOS.values()]


@app.post("/api/open")
def open_case(body: Case):
    sc, traces, overall, found = case(body.scenario)
    shown = next((t for t in traces if t["trace_id"] in found["examples"]), traces[0])
    origin = attribute.origin(shown)
    return {"overall": overall, "carriers": [slo.evaluate(sc, c) | {"name": n} for c, n in sim.CARRIERS.items()],
            "found": found, "verdict": attribute.verdict(overall["decision"], found), "trace": shown,
            "origin_span": origin["span_id"] if origin else None, "notes": [{"kind": k, "text": v} for k, v in sc.notes],
            "fixes": [{"key": k, "text": v} for k, v in attribute.FIXES.items()]}


@app.post("/api/investigate")
def ask(body: Case, request: Request):
    sc, traces, _, found = case(body.scenario)
    return investigate(sc, traces, found, visitor=request.headers.get("x-forwarded-for", "").split(",")[0].strip())


@app.post("/api/act")
def act(body: Act):
    _, _, overall, found = case(body.scenario)
    if body.action not in attribute.FIXES:
        raise HTTPException(422, "unknown action")
    allowed, why = attribute.gate(body.action, overall["decision"], found)
    return {"allowed": allowed, "why": why, "simulated": attribute.FIXES[body.action] if allowed else None}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/rules.yaml", response_class=PlainTextResponse)
def rules_yaml():
    return slo.rules_yaml()

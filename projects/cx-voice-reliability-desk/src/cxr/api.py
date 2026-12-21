from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import llm, model, plan

app = FastAPI(title="cx-voice-reliability-desk")
STATIC = Path(__file__).parent / "static"


def _incident(name: str) -> str:
    if name not in model.INCIDENTS:
        raise HTTPException(404, "unknown incident")
    return name


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text()


@app.get("/api/incidents")
def incidents():
    return {"slo": model.SLO, "vendors": model.VENDORS, "incidents": [{"id": k, "title": v["title"], "signal": v["signal"], "region": v["region"]} for k, v in model.INCIDENTS.items()]}


@app.get("/api/triage/{incident}")
def triage(incident: str):
    state = model.fleet()
    before = model.observe(state, _incident(incident))
    res = plan.evaluate(state, incident)
    rec = plan.recommend(res, before)
    return {"incident": incident, "title": model.INCIDENTS[incident]["title"], "before": before, "breaches": model.breaches(before),
            "burn_rate": model.burn_rate(before), "usage": model.usage(before), "options": res, "recommended": rec}


@app.get("/api/dependencies")
def dependencies():
    return model.dependencies()


class DrillIn(BaseModel):
    dependency: str


@app.post("/api/drill")
def drill(body: DrillIn):
    res = model.drill(body.dependency)
    if res is None:
        raise HTTPException(404, "unknown dependency")
    return res


class ConfigIn(BaseModel):
    incident: str
    option: str


@app.post("/api/config")
def config(body: ConfigIn):
    _incident(body.incident)
    opt = next((o for o in plan.evaluate(model.fleet(), body.incident) if o["id"] == body.option), None)
    if opt is None:
        raise HTTPException(404, "no such option")
    if not opt["gate"]["allowed"]:
        raise HTTPException(409, "blocked by the gate: " + "; ".join(opt["gate"]["reasons"]))
    return plan.vendor_config(opt["region"], opt)


class NarrateIn(BaseModel):
    incident: str


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    _incident(body.incident)
    state = model.fleet()
    res = plan.evaluate(state, body.incident)
    rec = plan.recommend(res, model.observe(state, body.incident))
    facts, template = plan.facts(body.incident, res, rec)
    note = llm.narrate(facts, template, request.headers.get("x-visitor-id", request.client.host if request.client else ""))
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}

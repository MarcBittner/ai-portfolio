from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import data

app = FastAPI(title="platform-team-operating-model-desk")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/estate")
def estate():
    return data.estate()


@app.get("/api/slos")
def slos():
    return data.slos()


@app.get("/api/incidents")
def incidents():
    return [{"id": k, "title": v["title"], "tool": v["tool"], "severity": v["severity"]} for k, v in data.INCIDENTS.items()]


def _get(iid: str) -> dict:
    inc = data.INCIDENTS.get(iid)
    if not inc:
        raise HTTPException(404, "unknown incident")
    return inc


@app.get("/api/incidents/{iid}")
def incident(iid: str):
    inc = _get(iid)
    slo = next(s for s in data.slos() if s["tool"] == inc["tool"])
    return {"id": iid, **inc, "slo": slo, "timeline": [{"at": a, "event": b} for a, b in inc["timeline"]]}


@app.get("/api/incidents/{iid}/postmortem")
def postmortem(iid: str):
    inc = _get(iid)
    slo = next(s for s in data.slos() if s["tool"] == inc["tool"])
    md = [
        f"# Postmortem: {inc['title']}",
        f"Severity {inc['severity']} · tool: {slo['name']} · SLO {slo['target']}% ({slo['sli']})",
        "",
        "## Impact",
        f"Business units affected: {', '.join(inc['blast'])}. Error budget remaining after the incident: {slo['budget_remaining_pct']}% ({slo['policy']}).",
        "",
        "## Timeline",
        *[f"- {a} {b}" for a, b in inc["timeline"]],
        "",
        "## Cause",
        inc["cause"],
        "",
        "## Mitigation",
        inc["mitigation"],
        "",
        "## Follow-up actions",
        *[f"- [ ] {x}" for x in inc["actions"]],
        "",
        "Blameless: describes system conditions and decisions, not individuals.",
    ]
    return {"markdown": "\n".join(md)}


@app.get("/api/roadmap")
def roadmap():
    return data.roadmap()


@app.get("/api/operating-model")
def operating_model():
    return data.operating_model()

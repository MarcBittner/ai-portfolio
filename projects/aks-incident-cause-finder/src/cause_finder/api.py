from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from .analyze import _log_gb_minute, analyze, impact
from .remedy import fix_for, postmortem
from .telemetry import SCENARIOS, SERVICES, clock, generate

app = FastAPI(title="AKS incident cause finder")
STATIC = Path(__file__).parent / "static"


@lru_cache
def _case(incident_id: str):
    if incident_id not in SCENARIOS:
        raise HTTPException(404, "unknown incident")
    sc = SCENARIOS[incident_id]
    window = generate(incident_id)
    return sc, window, analyze(window, sc.service)


def _series(points):
    return {
        "error_rate_pct": [round(100 * p.errors / max(p.requests, 1), 3)
                           for p in points],
        "p95_ms": [p.p95_ms for p in points],
        "log_mb_per_min": [round(_log_gb_minute(p) * 1000, 2) for p in points],
        "requests_per_min": [p.requests for p in points],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/incidents")
def incidents():
    rows = []
    for incident_id in SCENARIOS:
        sc, _, result = _case(incident_id)
        first = result["alerts"][0]
        rows.append({
            "id": sc.id, "title": sc.title, "service": sc.service,
            "alert": first["rule"], "fired": clock(first["minute"]),
        })
    return {"cluster_services": list(SERVICES), "incidents": rows}


@app.get("/api/incidents/{incident_id}")
def incident(incident_id: str):
    sc, window, result = _case(incident_id)
    fix = fix_for(result["cause"], sc.service) if result["cause"] else None
    return {
        "id": sc.id, "title": sc.title, "service": sc.service,
        "onset": result["onset"], "onset_time": clock(result["onset"]),
        "alerts": [{**a, "time": clock(a["minute"])} for a in result["alerts"]],
        "changes": [{**vars(c), "time": clock(c.minute)} for c in window.changes],
        "series": _series(window.series[sc.service]),
        "cause": result["cause"], "hypotheses": result["hypotheses"],
        "new_log_messages": result["new_log_messages"],
        "impact": result["impact"], "fix": fix,
    }


@app.post("/api/incidents/{incident_id}/replay")
def replay(incident_id: str):
    sc, _, result = _case(incident_id)
    points = generate(incident_id, fixed=True).series[sc.service]
    return {"before": result["impact"], "after": impact(points),
            "series": _series(points)}


@app.get("/api/incidents/{incident_id}/postmortem",
         response_class=PlainTextResponse)
def draft(incident_id: str, price_per_gb: float = Query(2.30, ge=0, le=100)):
    sc, window, result = _case(incident_id)
    if not result["cause"]:
        raise HTTPException(409, "no single cause is supported yet")
    after = impact(generate(incident_id, fixed=True).series[sc.service])
    return postmortem(sc.title, sc.service, result, window.changes,
                      fix_for(result["cause"], sc.service), after, price_per_gb)

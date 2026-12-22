from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from . import rules, scenario
from .slo import BY_KEY

app = FastAPI(title="Tracking error budget desk")
INDEX = Path(__file__).parent / "static" / "index.html"
Actions = Query(default=[])


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(action: list[str] = Actions):
    return scenario.view(action)


@app.get("/api/gate/{service}")
def gate(service: str, action: list[str] = Actions):
    if service not in BY_KEY:
        raise HTTPException(404, "unknown service")
    s = next(x for x in scenario.view(action)["services"] if x["key"] == service)
    return JSONResponse({"service": service, "gate": s["gate"], "reason": s["reason"]}, status_code=409 if s["gate"] == "HOLD" else 200)


@app.get("/api/incident", response_class=PlainTextResponse)
def incident(action: list[str] = Actions):
    return scenario.incident_record(action)


@app.get("/api/rules.yaml", response_class=PlainTextResponse)
def prometheus_rules():
    return rules.render()

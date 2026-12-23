from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .analysis import propose, report
from .incidents import BY_ID, INCIDENTS, Incident
from .sim import Settings

app = FastAPI(title="Queue incident root cause desk")
INDEX = Path(__file__).parent / "static" / "index.html"


def _incident(incident_id: str) -> Incident:
    if incident_id not in BY_ID:
        raise HTTPException(404, "No such incident")
    return BY_ID[incident_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/api/incidents")
def incidents() -> list[dict]:
    return [
        {**asdict(i), "settings": i.settings.model_dump(), "proposed": propose(i).model_dump()} for i in INCIDENTS
    ]


@app.post("/api/incidents/{incident_id}/replay")
def replay(incident_id: str, candidate: Settings) -> dict:
    return report(_incident(incident_id), candidate)

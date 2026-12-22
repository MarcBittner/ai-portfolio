from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import terraform
from .store import Store

app = FastAPI(title="Care platform release gate")
store = Store()
STATIC = Path(__file__).parent / "static"


class Outage(BaseModel):
    minutes: int = Field(ge=1, le=600)
    cause: str = Field(min_length=3, max_length=80)


def _service(service_id: str) -> dict:
    service = store.service(service_id)
    if not service:
        raise HTTPException(404, "unknown service")
    return service


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    with store.lock:
        return {"services": store.board(), "repeats": store.repeats(), "incidents": store.incidents, "toil": store.toil_report()}


@app.post("/api/reset")
def reset() -> dict:
    with store.lock:
        store.reset()
    return state()


@app.post("/api/services/{service_id}/outages")
def outage(service_id: str, body: Outage) -> dict:
    with store.lock:
        store.record_outage(_service(service_id), body.minutes, body.cause.strip())
    return state()


@app.get("/api/services/{service_id}/terraform", response_class=PlainTextResponse)
def service_terraform(service_id: str) -> str:
    return terraform.render(_service(service_id))


@app.get("/api/incidents/{incident_id}/postmortem", response_class=PlainTextResponse)
def postmortem(incident_id: str) -> str:
    with store.lock:
        text = store.postmortem(incident_id)
    if text is None:
        raise HTTPException(404, "unknown incident")
    return text


@app.post("/api/toil/{toil_id}/automate")
def automate(toil_id: str) -> dict:
    with store.lock:
        if not any(t["id"] == toil_id for t in store.toil):
            raise HTTPException(404, "unknown task")
        store.automated.add(toil_id)
    return state()

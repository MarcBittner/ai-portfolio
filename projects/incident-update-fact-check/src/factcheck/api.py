from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .store import Refused, Store, stale, view

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="incident-update-fact-check")
store = Store()


class To(BaseModel):
    audience: Literal["status_page", "customers", "leadership"]


class Update(To):
    text: str = Field(min_length=1, max_length=2000)


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": e.detail, "findings": e.findings}, e.status)


def current() -> dict:
    return view(store.snapshot())


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return current()


@app.post("/api/reset")
def reset():
    store.reset()
    return current()


@app.post("/api/incidents/{incident_id}/check")
def check(incident_id: str, body: Update):
    return {"findings": store.check(incident_id, body.audience, body.text)}


@app.post("/api/incidents/{incident_id}/draft")
def draft(incident_id: str, body: To):
    store.check(incident_id, body.audience, "-")
    snap = store.snapshot()
    wrong = stale(snap, incident_id)
    return ai.draft(snap, incident_id, body.audience, bool(wrong and wrong["audience"] == body.audience))


@app.post("/api/incidents/{incident_id}/publish")
def publish(incident_id: str, body: Update):
    store.publish(incident_id, body.audience, body.text)
    return {"outcome": "sent", "state": current()}


@app.post("/api/incidents/{incident_id}/retry")
def retry(incident_id: str):
    return {"outcome": store.retry(incident_id), "state": current()}


@app.post("/api/incidents/{incident_id}/reading")
def reading(incident_id: str):
    return {"note": store.reading(incident_id), "state": current()}


@app.post("/api/incidents/{incident_id}/signoff")
def signoff(incident_id: str):
    store.signoff(incident_id)
    return {"state": current()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
